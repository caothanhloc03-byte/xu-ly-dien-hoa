#!/usr/bin/env python3
"""
Lớp tương thích để điều khiển Origin 2018 (và 2016-2020) — những bản mà thư viện `originpro` KHÔNG hỗ trợ (originpro cần Origin 2021+).

Cách làm: nói chuyện với Origin qua COM (`Origin.ApplicationSI`, cần pywin32) và gửi lệnh LabTalk. Lớp này mô phỏng đúng phần giao diện của
`originpro` mà app đang dùng (new_book, new_graph, from_list/from_df, add_plot, axis, label, rescale, set_xlim/ylim, save_fig, save, exit...),
nên ve_origin.py, ve_xps_origin.py, ve_xrd_origin.py, ve_gcd_origin.py dùng chung mà không phải viết lại.

Mọi lệnh LabTalk thất bại đều được in ra (kèm nội dung lệnh) để dễ chẩn đoán; phần lớn lệnh trang trí được app bọc try/except nên hình vẫn ra tiếp.
"""
import math
import os
import re

oext = True                      # giống originpro: đang điều khiển Origin bên ngoài qua COM
MISSING = -1.23456789e-300        # giá trị "thiếu" của Origin
_app = None
_nhat_ky = []                     # (lenh, ket_qua) gần nhất, để chẩn đoán
LOI_LENH = []                     # các lệnh bị Origin từ chối


# ====================== KẾT NỐI COM ======================
KICH_BAN_PS = r"""
$ErrorActionPreference = 'Stop'
[Console]::InputEncoding = New-Object System.Text.UTF8Encoding($false)
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
$inv = [System.Globalization.CultureInfo]::InvariantCulture
function Tra($h) { [Console]::Out.WriteLine(($h | ConvertTo-Json -Compress)); [Console]::Out.Flush() }
try { $o = New-Object -ComObject Origin.ApplicationSI; Tra @{ok=$true; v='ready'} }
catch { Tra @{ok=$false; err=$_.Exception.Message}; exit 1 }
while (($dong = [Console]::In.ReadLine()) -ne $null) {
  try {
    $r = $dong | ConvertFrom-Json
    switch ($r.op) {
      'exec' { $v = $o.Execute([string]$r.a); Tra @{ok=$true; v=[bool]$v} }
      'str'  { try { $v = $o.LTStr([string]$r.a) } catch { $v = $o.GetLTStr([string]$r.a) }; Tra @{ok=$true; v=[string]$v} }
      'var'  { try { $v = $o.LTVar([string]$r.a) } catch { $v = $o.GetLTVar([string]$r.a) }; Tra @{ok=$true; v=[double]$v} }
      'vis'  { $o.Visible = [int]$r.a; Tra @{ok=$true; v=$true} }
      'put'  {
        $ds = [System.IO.File]::ReadAllLines([string]$r.f, [System.Text.Encoding]::UTF8)
        $nr = $ds.Length; $nc = ($ds[0].Split(',')).Length
        $arr = New-Object 'object[,]' $nr, $nc
        for ($i = 0; $i -lt $nr; $i++) { $c = $ds[$i].Split(','); for ($j = 0; $j -lt $nc; $j++) { $arr[$i, $j] = [double]::Parse($c[$j], $inv) } }
        $v = $o.PutWorksheet([string]$r.n, $arr, [int]$r.r, [int]$r.c)
        Tra @{ok=$true; v=[bool]$v}
      }
      'exit' { try { $o.Exit() } catch {}; Tra @{ok=$true; v=$true}; exit 0 }
      default { Tra @{ok=$false; err='lenh khong biet'} }
    }
  } catch { Tra @{ok=$false; err=$_.Exception.Message} }
}
"""


class CauPowerShell:
    """Thay cho pywin32: giữ một tiến trình PowerShell (có sẵn trong Windows) giữ đối tượng COM Origin.ApplicationSI,
    trao đổi từng dòng JSON qua stdin/stdout. Cùng giao diện (Execute, GetLTStr, GetLTVar, PutWorksheet, Visible, Exit) như đối tượng COM."""

    def __init__(self, lenh=None):
        import base64
        import subprocess
        if lenh is None:
            ma = base64.b64encode(KICH_BAN_PS.encode("utf-16-le")).decode("ascii")
            lenh = ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-EncodedCommand", ma]
        co = {"creationflags": 0x08000000} if os.name == "nt" else {}
        self.p = subprocess.Popen(lenh, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                  text=True, encoding="utf-8", bufsize=1, **co)
        dau = self._doc()
        if not dau.get("ok"):
            raise RuntimeError(dau.get("err", "PowerShell khong tao duoc Origin.ApplicationSI"))

    def _doc(self):
        import json
        dong = self.p.stdout.readline()
        if not dong:
            loi = ""
            try:
                loi = self.p.stderr.read()[:500]
            except Exception:                                    # noqa: BLE001
                pass
            raise RuntimeError("PowerShell cau noi Origin da dung. " + loi)
        return json.loads(dong)

    def _goi(self, **y):
        import json
        self.p.stdin.write(json.dumps(y, ensure_ascii=False) + "\n")
        self.p.stdin.flush()
        kq = self._doc()
        if not kq.get("ok"):
            raise RuntimeError(kq.get("err", "loi PowerShell"))
        return kq.get("v")

    def Execute(self, lenh):
        return self._goi(op="exec", a=lenh)

    def GetLTStr(self, ten):
        return self._goi(op="str", a=ten)

    def GetLTVar(self, ten):
        return self._goi(op="var", a=ten)

    def PutWorksheet(self, ten, bang, hang, cot):
        import tempfile
        with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8", newline="") as fh:
            for h in bang:
                fh.write(",".join(repr(float(x)) for x in h) + "\n")
            tam = fh.name
        try:
            return self._goi(op="put", n=ten, f=tam, r=int(hang), c=int(cot))
        finally:
            try:
                os.remove(tam)
            except OSError:
                pass

    @property
    def Visible(self):
        return 0

    @Visible.setter
    def Visible(self, v):
        self._goi(op="vis", a=int(v))

    def Exit(self):
        try:
            self._goi(op="exit")
        except Exception:                                        # noqa: BLE001
            pass
        try:
            self.p.terminate()
        except Exception:                                        # noqa: BLE001
            pass


def _lay_app():
    global _app
    if _app is None:
        loi_com = None
        try:
            import win32com.client as wc
            _app = wc.Dispatch("Origin.ApplicationSI")
        except ImportError:
            loi_com = "chua co pywin32"
        except Exception as e:                                   # noqa: BLE001
            raise RuntimeError(f"Khong ket noi duoc Origin qua COM ({e}). Hay cai/kich hoat Origin 2018 va chay app cung quyen voi Origin.") from e
        if _app is None:                                         # khong co pywin32 (vd ban exe): dung cau PowerShell co san cua Windows
            if os.name != "nt":
                raise RuntimeError("Chua cai pywin32 - can de dieu khien Origin 2018 qua COM (chi chay tren Windows).")
            try:
                _app = CauPowerShell()
            except Exception as e:                               # noqa: BLE001
                raise RuntimeError(f"Khong ket noi duoc Origin qua COM ({loi_com}; PowerShell: {e}). Hay cai/kich hoat Origin 2018 va chay app cung quyen voi Origin.") from e
        try:
            _app.Visible = 0
        except Exception:                                        # noqa: BLE001
            pass
    return _app


def dat_app(app):
    """Chỉ dùng khi kiểm thử: gắn đối tượng COM giả."""
    global _app
    _app = app


def _q(s):
    """Chuỗi trong dấu nháy LabTalk."""
    return '"' + str(s).replace('"', "'") + '"'


def chay(lenh):
    """Chạy một đoạn LabTalk; trả về True nếu Origin báo thành công."""
    app = _lay_app()
    try:
        kq = app.Execute(lenh)
    except Exception as e:                                       # noqa: BLE001
        LOI_LENH.append((lenh, str(e)))
        raise
    _nhat_ky.append((lenh, kq))
    if len(_nhat_ky) > 200:
        del _nhat_ky[:100]
    if kq is False:
        LOI_LENH.append((lenh, "Origin tra ve False"))
        raise RuntimeError(f"Origin tu choi lenh LabTalk: {lenh[:120]}")
    return True


def _chuoi(ten):
    """Đọc biến chuỗi LabTalk (ten dạng 'abc$')."""
    app = _lay_app()
    for cach in ("GetLTStr", "LTStr"):
        f = getattr(app, cach, None)
        if f is None:
            continue
        try:
            return str(f(ten) if callable(f) else f)
        except Exception:                                        # noqa: BLE001
            continue
    raise RuntimeError("Khong doc duoc bien chuoi LabTalk qua COM")


def _so(ten):
    app = _lay_app()
    for cach in ("GetLTVar", "LTVar"):
        f = getattr(app, cach, None)
        if f is None:
            continue
        try:
            return float(f(ten) if callable(f) else f)
        except Exception:                                        # noqa: BLE001
            continue
    raise RuntimeError("Khong doc duoc bien so LabTalk qua COM")


def lt_float(bieu_thuc):
    """Giá trị số của biểu thức LabTalk (ví dụ '@V', 'layer.x.from')."""
    chay(f"double _echem_v = {bieu_thuc};")
    return _so("_echem_v")


def lt_str(bieu_thuc):
    chay(f"string _echem_s$ = {bieu_thuc};")
    return _chuoi("_echem_s$")


def lt_exec(lenh):
    chay(lenh)


# ====================== HÀM CẤP MODULE (giống originpro) ======================
def set_show(hien=True):
    try:
        _lay_app().Visible = 1 if hien else 0
    except Exception:                                            # noqa: BLE001
        pass


def exit():                                                      # noqa: A001
    global _app
    if _app is not None:
        try:
            _app.Exit()
        except Exception:                                        # noqa: BLE001
            pass
        _app = None


def save(duong):
    """Lưu project. Origin 2018b+ dùng .opju (Unicode); bản cũ hơn dùng .opj — thử lần lượt."""
    duong = str(duong)
    goc, ext = os.path.splitext(duong)
    ds = [duong] if ext.lower() in (".opju", ".opj") else [goc + ".opju", goc + ".opj"]
    if ext.lower() in (".opju", ".opj"):
        ds.append(goc + (".opj" if ext.lower() == ".opju" else ".opju"))
    loi = None
    for p in ds:
        try:
            chay(f"save {_q(p)};")
            return p
        except Exception as e:                                   # noqa: BLE001
            loi = e
    raise RuntimeError(f"Khong luu duoc project Origin: {loi}")


def _ten_cua_so_hien_hanh():
    return _chuoi("%H")


def new_book(loai="w", lname=None, hidden=False):
    chay("newbook;")
    ten = _ten_cua_so_hien_hanh()
    b = Book(ten)
    if lname:
        b.lname = lname
    return b


def new_graph(lname=None, template="line", hidden=False):
    mau = template or "line"
    if os.path.exists(str(mau)):
        mau = os.path.splitext(str(mau))[0] if str(mau).lower().endswith((".otp", ".otpu")) else str(mau)
    chay(f"win -t plot {_q(mau) if (os.sep in mau or ' ' in mau) else mau};")
    ten = _ten_cua_so_hien_hanh()
    g = Graph(ten)
    if lname:
        g.lname = lname
    return g


def _nen_tren_ten(ten):
    return f"win -a {ten};"


# ====================== SỔ DỮ LIỆU ======================
def _chu_cot(n):
    n += 1
    s = ""
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def _so_cot(c):
    """'A' -> 1, 'AB' -> 28; số thì giữ nguyên (1-based)."""
    if isinstance(c, (int, float)):
        return int(c)
    n = 0
    for ch in str(c).strip().upper():
        n = n * 26 + (ord(ch) - 64)
    return n


def _sach(v):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return MISSING
    return MISSING if (math.isnan(x) or math.isinf(x)) else x


class Book:
    def __init__(self, ten):
        self.ten = ten
        self._sheets = [Sheet(self, 1)]

    def __getitem__(self, i):
        return self._sheets[i]

    def __len__(self):
        return len(self._sheets)

    @property
    def lname(self):
        return self._ln if hasattr(self, "_ln") else ""

    @lname.setter
    def lname(self, v):
        self._ln = v
        chay(f"{_nen_tren_ten(self.ten)} page.longname$ = {_q(v)};")

    def lt_exec(self, lenh):
        chay(f"{_nen_tren_ten(self.ten)} {lenh}")


class Sheet:
    def __init__(self, book, chi_so):
        self.book = book
        self.chi_so = chi_so
        self._ncot = 0

    @property
    def ref(self):
        return f"[{self.book.ten}]{self.chi_so}!"

    def _kich_hoat(self):
        return f"win -a {self.book.ten}; page.active = {self.chi_so}; "

    def lt_exec(self, lenh):
        chay(self._kich_hoat() + lenh)

    def _dat_du_lieu(self, cot0, cac_cot):
        """cac_cot: list các list số, bắt đầu từ cột cot0 (0-based). Thử PutWorksheet; không được thì nhập qua file CSV."""
        n = max((len(c) for c in cac_cot), default=0)
        if n == 0:
            return
        app = _lay_app()
        bang = tuple(tuple(_sach(c[i]) if i < len(c) else MISSING for c in cac_cot) for i in range(n))
        loi = None
        for ten in (f"[{self.book.ten}]{self.chi_so}", f"[{self.book.ten}]Sheet{self.chi_so}", self.book.ten):
            try:
                kq = app.PutWorksheet(ten, bang, 0, cot0)
                if kq is False:
                    continue
                self._ncot = max(self._ncot, cot0 + len(cac_cot))
                return
            except Exception as e:                               # noqa: BLE001
                loi = e
        # dự phòng: ghi CSV rồi impasc vào sheet (chỉ khi bắt đầu từ cột 1 và ghi cả bảng)
        if cot0 != 0:
            raise RuntimeError(f"PutWorksheet that bai: {loi}")
        import tempfile
        with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8", newline="") as fh:
            for i in range(n):
                fh.write(",".join("" if _sach(c[i] if i < len(c) else None) == MISSING else repr(float(c[i])) for c in cac_cot) + "\n")
            tam = fh.name
        try:
            self.lt_exec(f"impasc fname:={_q(tam)};")
            self._ncot = max(self._ncot, len(cac_cot))
        finally:
            try:
                os.remove(tam)
            except OSError:
                pass

    def _dat_thuoc_tinh(self, cot, lname="", units="", comments="", axis=None):
        c = cot + 1
        cac = []
        if lname != "":
            cac.append(f"wks.col{c}.lname$ = {_q(lname)};")
        if units:
            cac.append(f"wks.col{c}.unit$ = {_q(units)};")
        if comments:
            cac.append(f"wks.col{c}.comment$ = {_q(comments)};")
        if axis:
            ma = {"x": 4, "y": 1, "z": 6, "e": 3, "l": 5, "n": 2}.get(str(axis).lower()[:1])
            if ma:
                cac.append(f"wks.col{c}.type = {ma};")
        if cac:
            self.lt_exec(" ".join(cac))

    def from_list(self, cot, du_lieu, lname="", units="", comments="", axis=None):
        self._dat_du_lieu(int(cot), [list(du_lieu)])
        self._dat_thuoc_tinh(int(cot), lname, units, comments, axis)

    def from_df(self, df, addindex=False, head=True):
        cot = [df[c].tolist() for c in df.columns]
        self._dat_du_lieu(0, cot)
        for i, c in enumerate(df.columns):
            self._dat_thuoc_tinh(i, str(c))

    def cols_axis(self, truc, c1, c2=None):
        c2 = c1 if c2 is None else c2
        for c in range(int(c1), int(c2) + 1):
            self._dat_thuoc_tinh(c, axis=truc)

    @property
    def cols(self):
        return self._ncot


# ====================== ĐỒ THỊ ======================
class Graph:
    def __init__(self, ten):
        self.ten = ten
        self._lop = {}

    def __getitem__(self, i):
        if i < 0 or i >= len(self):
            raise IndexError(i)
        if i not in self._lop:
            self._lop[i] = Layer(self, i + 1)
        return self._lop[i]

    def __len__(self):
        try:
            chay(f"{_nen_tren_ten(self.ten)}")
            return max(int(lt_float("page.nlayers")), 1)
        except Exception:                                        # noqa: BLE001
            return 1

    @property
    def lname(self):
        return getattr(self, "_ln", "")

    @lname.setter
    def lname(self, v):
        self._ln = v
        chay(f"{_nen_tren_ten(self.ten)} page.longname$ = {_q(v)};")

    def lt_exec(self, lenh):
        chay(f"{_nen_tren_ten(self.ten)} {lenh}")

    def save_fig(self, duong, width=None, dpi=300, **kw):
        duong = os.path.abspath(str(duong))
        thu_muc, tep = os.path.split(duong)
        ten, ext = os.path.splitext(tep)
        loai = (ext[1:] or "png").lower()
        loai = "jpg" if loai == "jpeg" else loai
        rong = f" tr1.unit:=2 tr1.width:={int(width)}" if width else ""
        raster = f" tr2.{loai}.dotsperinch:={int(dpi)}" if loai in ("png", "jpg", "tif", "bmp") else ""
        os.makedirs(thu_muc, exist_ok=True)
        chay(f"{_nen_tren_ten(self.ten)} expGraph type:={loai} path:={_q(thu_muc)} filename:={_q(ten)} overwrite:=replace{rong}{raster};")
        return duong


class Plot:
    def __init__(self, lop, chi_so):
        self.lop = lop
        self.chi_so = chi_so

    @property
    def ref(self):
        return f"[{self.lop.graph.ten}]{self.lop.chi_so}!{self.chi_so}"

    def set_cmd(self, lenh):
        chay(f"{_nen_tren_ten(self.lop.graph.ten)} set {self.ref} {lenh};")

    @property
    def color(self):
        return getattr(self, "_mau", None)

    @color.setter
    def color(self, mau):
        h = str(mau).lstrip("#")
        r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
        self._mau = mau
        self.set_cmd(f"-c color({r},{g},{b})")

    @property
    def symbol_size(self):
        return getattr(self, "_cd", None)

    @symbol_size.setter
    def symbol_size(self, v):
        self._cd = v
        self.set_cmd(f"-z {int(round(float(v)))}")


class Truc:
    def __init__(self, lop, ten):
        self.lop = lop
        self.ten = ten                                             # "x" hoặc "y"

    def _nhan(self):
        return "xb" if self.ten == "x" else "yl"

    @property
    def title(self):
        return getattr(self, "_t", "")

    @title.setter
    def title(self, v):
        self._t = v
        self.lop.lt_exec(f"label -{self._nhan()} {_q(v)};")

    @property
    def scale(self):
        return getattr(self, "_s", "linear")

    @scale.setter
    def scale(self, v):
        self._s = v
        ma = {"linear": 0, "log10": 2, "log": 2, "ln": 3, "log2": 4, "reciprocal": 5}.get(str(v).lower(), 0)
        self.lop.lt_exec(f"layer.{self.ten}.type = {ma};")


class DoiTuong:
    """Nhãn/chú thích trong đồ thị (XB, YL, Legend, nhãn thêm bằng add_label)."""
    def __init__(self, lop, ten):
        self.lop = lop
        self.ten = ten

    def __bool__(self):
        return True

    def set_int(self, thuoc_tinh, gia_tri):
        self.lop.lt_exec(f"{self.ten}.{thuoc_tinh} = {int(gia_tri)};")

    def set_float(self, thuoc_tinh, gia_tri):
        self.lop.lt_exec(f"{self.ten}.{thuoc_tinh} = {float(gia_tri)};")

    @property
    def text(self):
        try:
            return self.lop.lt_str(f"{self.ten}.text$")
        except Exception:                                          # noqa: BLE001
            return ""

    @text.setter
    def text(self, v):
        v = str(v)
        if "\n" not in v:
            self.lop.lt_exec(f"{self.ten}.text$ = {_q(v)};")
            return
        dong = v.split("\n")
        try:                                                       # ghép bằng char(10): không để xuống dòng thật trong chuỗi LabTalk
            self.lop.lt_exec(f"{self.ten}.text$ = " + " + char(10) + ".join(_q(d) for d in dong) + ";")
        except Exception:                                          # noqa: BLE001
            self.lop.lt_exec(f"{self.ten}.text$ = {_q(chr(10).join(dong))};")

    @property
    def name(self):
        return self.ten

    def remove(self):
        self.lop.lt_exec(f"label -r {self.ten};")


class Layer:
    def __init__(self, graph, chi_so):
        self.graph = graph
        self.chi_so = chi_so
        self._so_duong = 0
        self._nhan_them = 0

    # --- chạy lệnh trong ngữ cảnh lớp này
    def lt_exec(self, lenh):
        chay(f"win -a {self.graph.ten}; page.active = {self.chi_so}; {lenh}")

    def lt_str(self, bieu_thuc):
        self.lt_exec(f"string _echem_s$ = {bieu_thuc};")
        return _chuoi("_echem_s$")

    def get_float(self, bieu_thuc):
        b = bieu_thuc if bieu_thuc.startswith("layer.") else "layer." + bieu_thuc
        self.lt_exec(f"double _echem_v = {b};")
        return _so("_echem_v")

    # --- vẽ
    def add_plot(self, wks, coly=None, colx=None, type=200, **kw):          # noqa: A002
        ym = _so_cot(coly if coly is not None else "B")
        xm = _so_cot(colx if colx is not None else "A")
        self.lt_exec(f"plotxy iy:={wks.ref}({xm},{ym}) plot:={int(type)} ogl:=[{self.graph.ten}]{self.chi_so}!;")
        self._so_duong += 1
        return Plot(self, self._so_duong)

    def rescale(self, *a, **k):
        self.lt_exec("layer -a;")

    def axis(self, ten):
        return Truc(self, str(ten).lower()[0])

    def set_xlim(self, begin=None, end=None, step=None):
        self._lim("x", begin, end, step)

    def set_ylim(self, begin=None, end=None, step=None):
        self._lim("y", begin, end, step)

    def _lim(self, t, b, e, s):
        c = []
        if b is not None:
            c.append(f"layer.{t}.from = {float(b)};")
        if e is not None:
            c.append(f"layer.{t}.to = {float(e)};")
        if s:
            c.append(f"layer.{t}.inc = {abs(float(s))};")
        if c:
            self.lt_exec(" ".join(c))

    @property
    def xlim(self):
        return (self.get_float("x.from"), self.get_float("x.to"))

    @property
    def ylim(self):
        return (self.get_float("y.from"), self.get_float("y.to"))

    def label(self, ten):
        return DoiTuong(self, ten)

    def add_label(self, text, x=0.5, y=0.5):
        """Nhãn mới tại (x, y) — x, y là tọa độ tương đối 0-1 trong khung; trả về đối tượng nhãn."""
        self._nhan_them += 1
        ten = f"txt{self._nhan_them}"
        self.lt_exec(f"label -a {float(x)} {float(y)} -n {ten} {_q(text)};")
        return DoiTuong(self, ten)

    def group(self, *a, **k):
        self.lt_exec("layer -g;")
