#!/usr/bin/env python3
"""
Xử lý file điện hóa thô và VẼ TRỰC TIẾP TRONG ORIGIN (Origin 2022 trở lên).
Hỗ trợ vẽ Nyquist EIS so sánh, CV ECSA đa tốc độ quét, Qs-LSV/TOF và Tafel từ Qs-LSV.
"""
import argparse
import math
import os
import sys

import numpy as np
import pandas as pd

import xu_ly_dien_hoa as xl

CHE_DO_CU = False        # True: dang dieu khien Origin cu (2018...) qua origin_2018 (COM + LabTalk) thay vi originpro


def _khoi_tao_origin():
    """Chon thu vien dieu khien Origin: originpro (Origin 2021+) hoac origin_2018 (COM + LabTalk, cho Origin 2018/2019/2020).
    ECHEM_ORIGIN_CU=1: ep dung origin_2018; =0: chi dung originpro. Mac dinh tu nhan ra theo phien ban Origin dang cai."""
    global CHE_DO_CU
    ep = os.environ.get("ECHEM_ORIGIN_CU", "").strip()
    if ep != "1":
        try:
            import originpro as o
        except ImportError:
            o = None
        if o is not None:
            try:
                v = float(o.lt_float("@V"))
            except Exception:
                v = None
            if v is None and ep != "0":
                pass                                       # khong doc duoc phien ban (vd Origin cu lam originpro loi): thu che do cu
            elif v is None or v >= 9.75 or ep == "0":
                return o
            if v is not None:
                try:
                    o.exit()                               # dong ban Origin originpro vua mo de che do cu tu mo lai
                except Exception:
                    pass
        elif ep == "0":
            sys.exit("Chua cai originpro. Hay chay:  python -m pip install originpro   (can Windows + Origin 2021 tro len)")
    try:
        import origin_2018 as o2
    except ImportError:
        sys.exit("Chua cai originpro (Origin 2021+) va khong co origin_2018.py (Origin 2018).")
    CHE_DO_CU = True
    print("  (Origin cu: dieu khien bang COM + LabTalk, khong dung originpro)")
    return o2


class _OriginLuoi:
    """Giu ten `op` cho moi noi dang dung, nhung chi ket noi Origin khi that su dung (import ve_origin khong mo Origin)."""
    _that = None

    def _lay(self):
        if _OriginLuoi._that is None:
            _OriginLuoi._that = _khoi_tao_origin()
        return _OriginLuoi._that

    def __getattr__(self, ten):
        return getattr(self._lay(), ten)


op = _OriginLuoi()


# ====================== TIỆN ÍCH ORIGIN ======================
def chu_cot(n):
    n += 1
    s = ""
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def lt(doi_tuong, lenh):
    try:
        doi_tuong.lt_exec(lenh)
    except Exception as e:
        print(f"  (canh bao) lenh Origin that bai: {lenh[:60]}  [{e}]")


def tao_so(ten):
    book = op.new_book("w")
    try:
        book.lname = ten
    except Exception:
        pass
    return book, book[0]


def ghi_cot(wks, vi_tri, du_lieu, ten, don_vi="", ghi_chu="", truc="Y"):
    wks.from_list(vi_tri, [float(x) for x in du_lieu], lname=ten, units=don_vi, comments=ghi_chu, axis=truc)


def tao_do_thi(ten, template):
    mau = template if (template and os.path.exists(template)) else (template or "line")
    try:
        return op.new_graph(lname=ten, template=mau)
    except TypeError:
        return op.new_graph(template=mau)


def dat_mau(p, mau):
    """Đặt màu đường: thử thuộc tính color (hex); Origin cũ không nhận thì dùng lệnh LabTalk set %C -c color(r,g,b)."""
    try:
        p.color = mau
        return
    except Exception:
        pass
    try:
        h = str(mau).lstrip("#")
        r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
        p.set_cmd(f"-c color({r},{g},{b})")
    except Exception as e:
        print(f"  (canh bao) khong dat duoc mau {mau}: {e}")


def phien_ban_origin():
    """In phiên bản Origin đang điều khiển (nội bộ: 2021 = 9.8, 2022 = 9.9, 2023 = 10.0, 2024 = 10.1, 2025 = 10.2)."""
    try:
        v = float(op.lt_float("@V"))
    except Exception:
        return None
    ten = {9.0: "2012", 9.1: "2014", 9.2: "2015", 9.3: "2016", 9.4: "2017", 9.5: "2018", 9.6: "2019", 9.7: "2020", 9.8: "2021", 9.9: "2022", 10.0: "2023", 10.1: "2024", 10.2: "2025"}.get(round(v, 1), "")
    print(f"  Origin phien ban noi bo {v:g}" + (f" (Origin {ten})" if ten else ""))
    if 10.1 <= v < 10.1004:                       # Origin 2024 (ban dau): loi cua Origin ve gach tren moi chu, da sua tu Origin 2024b
        print("  (canh bao) Origin 2024 ban dau co loi hien thi dau gach tren moi chu (tieu de truc, chu thich, nhan). "
              "Day la loi cua Origin, khong phai cua app; hay cap nhat len Origin 2024b tro len (Help > Check for Updates).")
    if v < 9.75 and not CHE_DO_CU:
        print("  (canh bao) Origin cu hon 2021: thu vien originpro can Origin 2021 tro len - hinh co the khong ve duoc.")
    return v


def them_duong(gl, wks, cot_x, cot_y, mau, a, kieu=200):
    p = gl.add_plot(wks, coly=chu_cot(cot_y), colx=chu_cot(cot_x), type=kieu)
    if mau:
        dat_mau(p, mau)
    if kieu != 201:
        try:
            p.set_cmd(f"-w {int(round(500 * a.day_net))}")
        except Exception:
            pass
    if kieu in (201, 202):
        try:
            p.symbol_size = a.co_diem
        except Exception:
            pass
    return p


def dat_truc(gl, nhan_x, nhan_y, log_x=False):
    try:
        gl.axis("x").title = nhan_x
        gl.axis("y").title = nhan_y
    except Exception:
        pass
    if log_x:
        try:
            gl.axis("x").scale = "log10"
        except Exception:
            pass
    gl.rescale()


def dinh_dang_khung(gl, a):
    cs = a.co_chu_so if a.co_chu_so is not None else a.co_chu      # co chu so tren truc
    d = a.day_khung
    n_phu = a.vach_phu_so
    kieu_vach = 2 + (8 if n_phu > 0 else 0)       # bit: 2 = vach chinh huong ra, 8 = vach phu huong ra
    day_chinh = a.vach_chinh_day if a.vach_chinh_day is not None else d
    day_phu = a.vach_phu_day if a.vach_phu_day is not None else d
    cac_lenh = [
        "layer.x.showAxes=3", "layer.y.showAxes=3",
        f"layer.x.ticks={kieu_vach}", f"layer.y.ticks={kieu_vach}",
        "layer.x2.ticks=0", "layer.y2.ticks=0",
        f"layer.x.minorTicks={n_phu}", f"layer.y.minorTicks={n_phu}",
        f"layer.x.tickthickness={day_chinh}", f"layer.y.tickthickness={day_chinh}",
        f"layer.x.mtickthickness={day_phu}", f"layer.y.mtickthickness={day_phu}",
        f"layer.x.thickness={d}", f"layer.y.thickness={d}",
        f"layer.x2.thickness={d}", f"layer.y2.thickness={d}",
        f"layer.x.label.pt={cs}", f"layer.y.label.pt={cs}",
    ]
    if a.vach_chinh_dai is not None:
        cac_lenh += [f"layer.x.ticklength={a.vach_chinh_dai}", f"layer.y.ticklength={a.vach_chinh_dai}"]
    if a.vach_phu_dai is not None:
        cac_lenh += [f"layer.x.mticklength={a.vach_phu_dai}", f"layer.y.mticklength={a.vach_phu_dai}"]
    for c in cac_lenh:
        lt(gl, c + ";")
    if getattr(a, "khong_doi_khung", False):               # thu nghiem (gach tren chu): giu nguyen kich thuoc khung cua template
        return
    lt(gl, f"double dPW=page.width; double dPH=page.height; layer.unit=1; "
           f"layer.width=min(76, 72*dPH/dPW*{a.ti_le}); layer.height=layer.width*dPW/(dPH*{a.ti_le}); "
           f"layer.left=17; layer.top=8;")


def cuc_dai(*mang):
    """Gia tri lon nhat cua nhieu day so (bo qua NaN)."""
    v = [float(np.nanmax(np.asarray(m, dtype=float))) for m in mang if len(m)]
    return max(v) if v else None


def khoang_tu_args(a):
    """Khoang truc nguoi dung nhap: {"x": (min, max, buoc), "y": (...)}; None = de tu dong."""
    return {"x": (a.x_min, a.x_max, a.x_buoc), "y": (a.y_min, a.y_max, a.y_buoc)}


def dat_khoang_truc(gl, x_max, y_max, le, khoang=None):
    """Dat khoang truc.
    - Gia tri nguoi dung nhap (min / max / buoc) duoc uu tien.
    - Cho trong thi: min & buoc lay tu Origin tu dong, max = du lieu lon nhat + `le` x buoc chia chinh."""
    khoang = khoang or {}
    for tr, vmax in (("x", x_max), ("y", y_max)):
        t_min, t_max, t_buoc = khoang.get(tr, (None, None, None))
        if t_min is None and t_max is None and t_buoc is None and (vmax is None or le is None or le < 0):
            continue
        try:
            dau = t_min if t_min is not None else gl.get_float(f"{tr}.from")
            buoc = t_buoc if t_buoc is not None else gl.get_float(f"{tr}.inc")
            if t_max is not None:
                cuoi = t_max
            elif vmax is not None and le is not None and le >= 0:
                cuoi = vmax + le * buoc
            else:
                cuoi = gl.get_float(f"{tr}.to")
            if cuoi <= dau or buoc <= 0:
                print(f"  (canh bao) khoang truc {tr} khong hop le (min={dau}, max={cuoi}, buoc={buoc}) - bo qua")
                continue
            (gl.set_xlim if tr == "x" else gl.set_ylim)(begin=dau, end=cuoi, step=buoc)
        except Exception as e:
            print(f"  (canh bao) khong dat duoc khoang truc {tr}: {e}")


def dinh_dang_chu(gl, a, so_duong=0, chu_thich=True):
    """Dat co chu tieu de truc & chu thich bang API (khong dung lenh LabTalk xb./yl./legend)."""
    co_td = a.co_chu_td if a.co_chu_td is not None else (a.co_chu_so if a.co_chu_so is not None else a.co_chu)
    co_ct = a.co_chu_ct if a.co_chu_ct is not None else round(co_td * 0.85)
    cac = [("XB", co_td), ("YL", co_td)]
    if chu_thich:
        cac.append(("Legend", co_ct))
    for ten, co in cac:
        try:
            o = gl.label(ten)
            if o:
                o.set_int("fsize", int(co))
        except Exception as e:
            print(f"  (canh bao) khong dat duoc co chu {ten}: {e}")
    if chu_thich and len(so_duong if isinstance(so_duong, (list, tuple)) else range(so_duong)) > 0:
        try:
            lg = gl.label("Legend")
            if lg:
                cac_id = list(so_duong) if isinstance(so_duong, (list, tuple)) else range(1, so_duong + 1)
                lg.text = "\n".join(f"\\l({i}) %({i})" for i in cac_id)
        except Exception as e:
            print(f"  (canh bao) khong dat duoc noi dung chu thich: {e}")


def lam_sach_chu(gl):
    """Bo moi chuoi \\ab(...) (dau gach TREN chu) con sot trong tieu de truc / chu thich; in noi dung that cua tung chu thich de chan doan."""
    import re
    for ten in ("XB", "YL", "XT", "YR", "Legend"):
        try:
            o = gl.label(ten)
            if not o:
                continue
            t = o.text
            if t and re.search(r"\\a[bdt]\(", t):
                moi = re.sub(r"\\a[bdt]\(([^()]*)\)", r"\1", t)
                o.text = moi
                print(f"  (da go gach tren chu) {ten}: {t!r} -> {moi!r}")
            elif ten != "Legend":
                print(f"  [chu] {ten}: {t!r}")
        except Exception as e:
            print(f"  (canh bao) khong doc duoc chu {ten}: {e}")


def hoan_tat_hinh(gp, gl, a, thu_muc, ten, nhan_x, nhan_y, log_x=False, chu_thich=True,
                  x_max=None, y_max=None, so_duong=0, khoang=None, truoc_luu=None):
    dat_truc(gl, nhan_x, nhan_y, log_x)
    if not log_x:
        dat_khoang_truc(gl, x_max, y_max, a.le_max, khoang)
    dinh_dang_khung(gl, a)
    if not a.khong_chinh_chu:
        dinh_dang_chu(gl, a, so_duong, chu_thich)
    lam_sach_chu(gl)
    if truoc_luu:
        try:
            truoc_luu(gl)
        except Exception as e:
            print(f"  (canh bao) khong hoan tat duoc chu thich/nhan: {e}")
    duong = os.path.join(thu_muc, ten + ".png")
    gp.save_fig(duong, width=a.rong)
    print(f"  hinh: {duong}")


# ====================== CV / LSV / TAFEL ======================
def ve_cv_lsv_chong(loai, muc, a):
    ten = f"So_sanh_{loai}"
    _, wks = tao_so(ten)
    xs, ys = [], []
    for k, m in enumerate(muc):
        x, y = xl.duong_cv_lsv(m, a.chu_ky)
        xs.append(x)
        ys.append(y)
        ghi_cot(wks, 2 * k, x, "E", "V", m["nhan"], "X")
        ghi_cot(wks, 2 * k + 1, y, m["nhan"], "mA/cm2", m["nhan"], "Y")
    gp = tao_do_thi(ten, a.template)
    gl = gp[0]
    for k, m in enumerate(muc):
        them_duong(gl, wks, 2 * k, 2 * k + 1, m["mau"], a)
    hoan_tat_hinh(gp, gl, a, a.thu_muc_ra, ten, xl.NHAN_E, xl.NHAN_I,
                  x_max=cuc_dai(*xs), y_max=cuc_dai(*ys), so_duong=len(muc), khoang=khoang_tu_args(a))


# ====================== IT ======================
def ve_tafel_chong(muc, a):
    ten = "So_sanh_Tafel"
    _, wks = tao_so(ten)
    xs, ys = [], []
    for k, m in enumerate(muc):
        df_t, slope, a_s, b_i = xl.tafel_a(m["d"], a, ten=m["nhan"])
        nhan_s = f"{m['nhan']} ({slope:.1f} mV/dec)"
        lj = df_t["Log(J)"].to_numpy()
        xf = np.array([lj.min(), lj.max()])
        xs.append(lj)
        ys.append(df_t["Potential (V vs RHE)"].to_numpy())
        ghi_cot(wks, 4 * k, df_t["Log(J)"], "Log(J)", "", nhan_s, "X")
        ghi_cot(wks, 4 * k + 1, df_t["Potential (V vs RHE)"], nhan_s, "V", nhan_s, "Y")
        ghi_cot(wks, 4 * k + 2, xf, "Log(J) fit", "", nhan_s, "X")
        ghi_cot(wks, 4 * k + 3, a_s * xf + b_i, f"{nhan_s} fit", "V", nhan_s, "Y")
    gp = tao_do_thi(ten, a.template)
    gl = gp[0]
    for k, m in enumerate(muc):
        them_duong(gl, wks, 4 * k, 4 * k + 1, m["mau"], a, kieu=201)        # diem
        them_duong(gl, wks, 4 * k + 2, 4 * k + 3, m["mau"], a, kieu=200)    # duong fit
    hoan_tat_hinh(gp, gl, a, a.thu_muc_ra, ten, "Log(J)", xl.NHAN_POT,
                  x_max=cuc_dai(*xs), y_max=cuc_dai(*ys), khoang=khoang_tu_args(a),
                  so_duong=[2 * k + 1 for k in range(len(muc))])     # chu thich 1 dong / mau (bo dong cua duong fit)



def ve_it_chong(muc, a):
    ten = "So_sanh_IT"
    _, wks = tao_so(ten)
    xs, ys = [], []
    for k, (m, t, i) in enumerate(xl.duong_it(muc, a.noi_tiep)):
        xs.append(t)
        ys.append(i)
        ghi_cot(wks, 2 * k, t, "T", "h", m["nhan"], "X")
        ghi_cot(wks, 2 * k + 1, i, m["nhan"], "mA/cm2", m["nhan"], "Y")
    gp = tao_do_thi(ten, a.template)
    gl = gp[0]
    for k, m in enumerate(muc):
        them_duong(gl, wks, 2 * k, 2 * k + 1, m["mau"], a)
    hoan_tat_hinh(gp, gl, a, a.thu_muc_ra, ten, "T (h)", xl.NHAN_I,
                  x_max=cuc_dai(*xs), y_max=cuc_dai(*ys), so_duong=len(muc), khoang=khoang_tu_args(a))


def ve_tof(muc, a):
    """Hình TOF theo điện thế RHE (TOF = |I|/(nFN), N = Q/(nF)) bằng Origin; bảng số do tof_cv.chay ghi.
    Đường CV (J theo E) đã có trong hình CV chồng của app."""
    import tof_cv
    kq = tof_cv.chay(muc, a, a.thu_muc_ra, ve=False)
    if not kq:
        return
    _, dd = kq
    ten = "So_sanh_TOF"
    _, wks = tao_so(ten)
    xs, ys = [], []
    for k, (m, b) in enumerate(dd):
        xs.append(b[tof_cv.COT_E_RHE].to_numpy())
        ys.append(b[tof_cv.COT_TOF].to_numpy())
        ghi_cot(wks, 2 * k, b[tof_cv.COT_E_RHE], "E", "V vs RHE", m["nhan"], "X")
        ghi_cot(wks, 2 * k + 1, b[tof_cv.COT_TOF], m["nhan"], "s-1", m["nhan"], "Y")
    gp = tao_do_thi(ten, a.template)
    gl = gp[0]
    for k, (m, _) in enumerate(dd):
        them_duong(gl, wks, 2 * k, 2 * k + 1, m["mau"], a)
    hoan_tat_hinh(gp, gl, a, a.thu_muc_ra, ten, "Potential (V vs RHE)", "TOF (s\u207b\u00b9)",
                  x_max=cuc_dai(*xs), y_max=cuc_dai(*ys), so_duong=len(dd), khoang=khoang_tu_args(a))
    a.da_ve_tof_origin = True


def ve_qs_tof(a, ds):
    """Công cụ Qs-LSV & TOF bằng Origin: 3 hình - Qs_CV (đường CV), Qs_TOF (TOF theo E vs RHE, các điểm Qs-LSV nối nhau),
    Qs_LSV_J-E (đường phân cực Qs-LSV). Bảng số/CSV do qs_lsv.chay ghi."""
    import qs_lsv
    a.chong = False
    muc = [xl.nap_muc(p, a, k) for k, p in enumerate(ds)]
    kq = qs_lsv.chay(muc, a, a.thu_muc_ra, ve=False)
    if not kq:
        print("  (canh bao) khong co mau nao du CV + Qs-LSV de ve bang Origin.")
        return
    _, cac = kq
    # ---- (A) CV ----
    ten = "Qs_CV"
    _, wks = tao_so(ten)
    xs, ys = [], []
    for k, c in enumerate(cac):
        e, i = c["cv"][xl.COT_E].to_numpy(), c["cv"][xl.COT_I].to_numpy()
        xs.append(e)
        ys.append(i)
        ghi_cot(wks, 2 * k, e, "E", "V vs RHE", c["m"]["nhan"], "X")
        ghi_cot(wks, 2 * k + 1, i, c["m"]["nhan"], "mA/cm2", c["m"]["nhan"], "Y")
    gp = tao_do_thi(ten, a.template)
    gl = gp[0]
    for k, c in enumerate(cac):
        them_duong(gl, wks, 2 * k, 2 * k + 1, c["m"]["mau"], a)
    hoan_tat_hinh(gp, gl, a, a.thu_muc_ra, ten, "Potential (V vs RHE)", "Current density (mA cm\u207b\u00b2)",
                  x_max=cuc_dai(*xs), y_max=cuc_dai(*ys), so_duong=len(cac), khoang=khoang_tu_args(a))
    # ---- (B) TOF và đường phân cực Qs-LSV ----
    for ten, cot, nhan_y, nhan_don_vi in (("Qs_TOF", qs_lsv.C_TOF, "TOF (s\u207b\u00b9)", "s-1"),
                                          ("Qs_LSV_J-E", qs_lsv.C_J, "Current density (mA cm\u207b\u00b2)", "mA/cm2")):
        _, wks = tao_so(ten)
        xs, ys = [], []
        for k, c in enumerate(cac):
            qs = c["qs"]
            xs.append(qs[qs_lsv.C_E].to_numpy())
            ys.append(qs[cot].to_numpy())
            ghi_cot(wks, 2 * k, qs[qs_lsv.C_E], "E", "V vs RHE", c["m"]["nhan"], "X")
            ghi_cot(wks, 2 * k + 1, qs[cot], c["m"]["nhan"], nhan_don_vi, c["m"]["nhan"], "Y")
        gp = tao_do_thi(ten, a.template)
        gl = gp[0]
        for k, c in enumerate(cac):
            them_duong(gl, wks, 2 * k, 2 * k + 1, c["m"]["mau"], a, kieu=202)      # duong + diem
        hoan_tat_hinh(gp, gl, a, a.thu_muc_ra, ten, "Potential (V vs RHE)", nhan_y,
                      x_max=cuc_dai(*xs), y_max=cuc_dai(*ys), so_duong=len(cac), khoang=khoang_tu_args(a))


def ve_tafel_qs(a, duong_dan):
    """Hình Tafel từ Qs-LSV (Qs_Tafel): điểm đã dùng để fit + đường fit của từng mẫu; trục x = log|J|, trục y = E (V vs RHE) hoặc η (mV).
    duong_dan: JSON do tafel_qs.luu_diem_json ghi."""
    import json
    import numpy as np
    import tafel_qs
    with open(duong_dan, encoding="utf-8") as f:
        dl = json.load(f)
    cac = dl["mau"]
    if not cac:
        print("  (canh bao) khong co mau nao fit duoc Tafel de ve.")
        return
    ky, e0 = dl.get("kieu_y", "e"), dl.get("e0", 0.0)
    ten = "Qs_Tafel"
    _, wks = tao_so(ten)
    xs, ys = [], []
    for k, c in enumerate(cac):
        e, j, dung = np.array(c["e"]), np.array(c["j"]), np.array(c["dung"], bool)
        lg = np.log10(np.abs(j[dung]))
        y = tafel_qs.y_hien_thi(e[dung], ky, e0)
        x_fit = np.array([c["log_j_min"], c["log_j_max"]])
        y_fit = tafel_qs.y_hien_thi(c["a_V"] + c["b_mV"] / 1000.0 * x_fit, ky, e0)
        xs += [lg, x_fit]
        ys += [y, y_fit]
        b = 4 * k
        nh = f"{c['nhan']} ({abs(c['b_mV']):.1f} mV/dec)"
        ghi_cot(wks, b, lg, "log|J|", "mA/cm2", c["nhan"], "X")
        ghi_cot(wks, b + 1, y, c["nhan"], "V vs RHE" if ky == "e" else "mV", nh, "Y")
        ghi_cot(wks, b + 2, x_fit, "log|J| fit", "mA/cm2", c["nhan"], "X")
        ghi_cot(wks, b + 3, y_fit, c["nhan"] + " fit", "V vs RHE" if ky == "e" else "mV", nh, "Y")
    gp = tao_do_thi(ten, a.template)
    gl = gp[0]
    for k, c in enumerate(cac):
        them_duong(gl, wks, 4 * k, 4 * k + 1, c["mau"], a, kieu=201)        # điểm
        them_duong(gl, wks, 4 * k + 2, 4 * k + 3, c["mau"], a, kieu=200)    # đường fit
    hoan_tat_hinh(gp, gl, a, a.thu_muc_ra, ten, "log |J| (mA cm\u207b\u00b2)", "Potential (V vs RHE)" if ky == "e" else "Overpotential (mV)",
                  x_max=cuc_dai(*xs), y_max=cuc_dai(*ys), khoang=khoang_tu_args(a), so_duong=[2 * k + 1 for k in range(len(cac))])


# ====================== CDL NHIỀU MẪU ======================
def ve_cdl_nhieu(a, duong_dan):
    """Hình Cdl nhiều mẫu (Cdl_nhieu): ΔJ theo tốc độ quét, điểm + đường fit từng mẫu. duong_dan: JSON do cdl_nhieu.ghi_json ghi."""
    import numpy as np
    import cdl_nhieu
    dl = cdl_nhieu.doc_json(duong_dan)
    cac = dl["mau"]
    if not cac:
        print("  (canh bao) khong co mau nao de ve Cdl.")
        return
    nhan_y, _ = cdl_nhieu.he_y(dl.get("don_vi_y", "A"))
    don_vi = "mA/cm2" if nhan_y == 1.0 else "A/cm2"
    ten = "Cdl_nhieu"
    _, wks = tao_so(ten)
    xs, ys = [], []
    for k, c in enumerate(cac):
        v = np.array(c["v"])
        y = np.array(c["dj_mA"]) * nhan_y
        xf = np.array([v.min(), v.max()])
        yf = (c["cdl"] * xf + c["tung_mA"]) * nhan_y
        xs += [v, xf]
        ys += [y, yf]
        b = 4 * k
        nh = f"Cdl = {c['cdl']:.3g} mF/cm2"
        ghi_cot(wks, b, v, "Scan rate", "V/s", c["nhan"], "X")
        ghi_cot(wks, b + 1, y, c["nhan"], don_vi, nh, "Y")
        ghi_cot(wks, b + 2, xf, "Scan rate (fit)", "V/s", c["nhan"], "X")
        ghi_cot(wks, b + 3, yf, c["nhan"] + " fit", don_vi, nh, "Y")
    gp = tao_do_thi(ten, a.template)
    gl = gp[0]
    KY_HIEU_O = [1, 2, 3, 4, 5, 7, 8, 9, 10, 11]                      # vuong, tron, tam giac len/xuong, thoi... (moi mau 1 ky hieu)
    for k, c in enumerate(cac):
        pd_ = them_duong(gl, wks, 4 * k, 4 * k + 1, c["mau"], a, kieu=201)           # diem
        try:
            pd_.set_cmd(f"-k {KY_HIEU_O[k % len(KY_HIEU_O)]}")
            pd_.symbol_size = max(a.co_diem, 9)
        except Exception as e:
            print(f"  (canh bao) khong dat duoc ky hieu: {e}")
        pf = them_duong(gl, wks, 4 * k + 2, 4 * k + 3, c["mau"], a, kieu=200)        # duong fit: net dut
        try:
            pf.set_cmd("-d 1")
        except Exception as e:
            print(f"  (canh bao) khong dat duoc net dut: {e}")
    kh = khoang_tu_args(a)
    if kh["x"][0] is None:
        kh["x"] = (0.0, kh["x"][1], kh["x"][2])
    if kh["y"][0] is None:
        kh["y"] = (0.0, kh["y"][1], kh["y"][2])

    def chu_thich_va_nhan(gl_):
        co_ct = a.co_chu_ct if a.co_chu_ct is not None else round((a.co_chu_td if a.co_chu_td is not None else (a.co_chu_so if a.co_chu_so is not None else a.co_chu)) * 0.85)
        # chu thich: moi mau mot dong (chi diem, khong lap lai duong fit, khong ghi Cdl), cong thuc hoa hoc ha chi so duoi
        try:
            lg = gl_.label("Legend")
            if lg:
                lg.text = "\n".join(f"\\l({2 * k + 1}) {cdl_nhieu.cong_thuc_origin(c['nhan'])}" for k, c in enumerate(cac))
        except Exception as e:
            print(f"  (canh bao) khong dat duoc noi dung chu thich: {e}")
        x0, x1 = gl_.get_float("x.from"), gl_.get_float("x.to")
        y0, y1 = gl_.get_float("y.from"), gl_.get_float("y.to")
        lt(gl_, f"legend.x={x0 + 0.03 * (x1 - x0)}; legend.y={y1 - 0.02 * (y1 - y0)}; legend.background=0;")
        ti_le = a.ti_le                                           # chieu rong / chieu cao khung do thi
        for k, c in enumerate(cac):
            v = np.array(c["v"])
            xa, xb = float(v.min()), float(v.max())
            ya, yb = (c["cdl"] * xa + c["tung_mA"]) * nhan_y, (c["cdl"] * xb + c["tung_mA"]) * nhan_y
            goc = math.degrees(math.atan2((yb - ya) / (y1 - y0), (xb - xa) / (x1 - x0) / ti_le))
            xm = xa + 0.66 * (xb - xa)
            ym = (c["cdl"] * xm + c["tung_mA"]) * nhan_y + 0.05 * (y1 - y0)
            h = str(c["mau"] or "#000000").lstrip("#")
            r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
            txt = f"C\\-(dl) = {cdl_nhieu.dinh_dang_cdl(c['cdl'])} mF.cm\\+(-2)"
            nm = f"cdl{k + 1}"
            tc = "" if a.khong_chinh_chu else f" {nm}.fsize={co_ct}; {nm}.bold=1;"
            lt(gl_, f'label -a {xm} {ym} -n {nm} "{txt}"; {nm}.rotate={goc:.1f}; {nm}.color=color({r},{g},{b});{tc}')

    hoan_tat_hinh(gp, gl, a, a.thu_muc_ra, ten, "Scan rate (V s\u207b\u00b9)", "\u0394J (" + ("mA" if nhan_y == 1.0 else "A") + " cm\u207b\u00b2)",
                  x_max=cuc_dai(*xs), y_max=cuc_dai(*ys), so_duong=len(cac), khoang=kh, truoc_luu=chu_thich_va_nhan)
    print("  Cdl (mF/cm2): " + "; ".join(f"{c['nhan']} = {c['cdl']:.3g}" for c in cac))


# ====================== EIS SO SÁNH ======================
def ve_eis(muc, ten, a):
    _, wks = tao_so(ten)
    xs, ys = [], []
    for k, m in enumerate(muc):
        d, b = m["d"], 3 * k
        xs.append(d["Z' (ohm)"].to_numpy())
        ys.append(d["-Z'' (ohm)"].to_numpy())
        ghi_cot(wks, b, d["Z' (ohm)"], "Z'", "ohm", m["nhan"], "X")
        ghi_cot(wks, b + 1, d["-Z'' (ohm)"], m["nhan"], "ohm", m["nhan"], "Y")
    gp = tao_do_thi(f"{ten}_Nyquist", a.template)
    gl = gp[0]
    for k, m in enumerate(muc):
        them_duong(gl, wks, 3 * k, 3 * k + 1, m["mau"], a, kieu=202)
    hoan_tat_hinh(gp, gl, a, a.thu_muc_ra, f"{ten}_Nyquist", "Z' (Ω)", "-Z'' (Ω)", False,
                  x_max=cuc_dai(*xs), y_max=cuc_dai(*ys), so_duong=len(muc), khoang=khoang_tu_args(a))


# ====================== ECSA ======================
def ve_ecsa(ds, a):
    goc = os.path.join(a.thu_muc_ra, os.path.splitext(os.path.basename(ds[0]))[0])
    
    # 1. Vẽ chuỗi CV đa tốc độ quét
    ten_cv = "ECSA_CV_DaTocDo"
    _, wks_cv = tao_so(ten_cv)
    gp_cv = tao_do_thi(ten_cv, a.template)
    gl_cv = gp_cv[0]
    xs_cv, ys_cv = [], []
    
    for k, p in enumerate(ds):
        tho, _ = xl.doc_file_tho(p)
        d, loai = xl.xu_ly_cv_lsv(tho, a)
        ck = xl.chon_chu_ky(d, a.chu_ky)
        g = d[d["chu_ky"] == ck]
        v_rate = xl.toc_do_quet(d) * 1000
        nhan_v = f"{v_rate:.0f} mV/s"
        
        xs_cv.append(g[xl.COT_E].to_numpy())
        ys_cv.append(g[xl.COT_I].to_numpy())
        ghi_cot(wks_cv, 2 * k, g[xl.COT_E], "E", "V vs RHE", nhan_v, "X")
        ghi_cot(wks_cv, 2 * k + 1, g[xl.COT_I], nhan_v, "mA/cm2", nhan_v, "Y")
        mau = xl.BANG_MAU[k % len(xl.BANG_MAU)]
        them_duong(gl_cv, wks_cv, 2 * k, 2 * k + 1, mau, a, kieu=200)
        
    hoan_tat_hinh(gp_cv, gl_cv, a, a.thu_muc_ra, ten_cv, xl.NHAN_E, xl.NHAN_I,
                  x_max=cuc_dai(*xs_cv), y_max=cuc_dai(*ys_cv), so_duong=len(ds), khoang=khoang_tu_args(a))

    # 2. Vẽ đường tuyến tính Cdl
    b, he_so, tung, r2, e_chon, kq = xl.tinh_ecsa(ds, a, a.e_ecsa, a.cs, a.chu_ky, goc, ve=False)
    v = b["toc_do_quet (mV/s)"].to_numpy()
    y = b["(Ja-Jc)/2 (mA/cm2)"].to_numpy()
    xs = np.linspace(0, v.max(), 50)          # toc do quet, mV/s
    y_fit = he_so * (xs / 1000.0) + tung      # he_so tinh theo V/s (mF/cm2) nen phai doi mV/s -> V/s
    
    ten = "ECSA_Cdl"
    _, wks = tao_so(ten)
    ghi_cot(wks, 0, v, "Scan rate", "mV/s", "", "X")
    ghi_cot(wks, 1, y, "(Ja-Jc)/2", "mA/cm2", f"E = {e_chon:.4f} V vs RHE", "Y")
    ghi_cot(wks, 2, xs, "Scan rate (fit)", "mV/s", "", "X")
    ghi_cot(wks, 3, y_fit, "Fit", "mA/cm2", f"Cdl = {he_so:.4f} mF/cm2", "Y")
    
    gp = tao_do_thi(ten, a.template)
    gl = gp[0]
    them_duong(gl, wks, 0, 1, xl.MAU, a, kieu=201)
    them_duong(gl, wks, 2, 3, xl.MAU, a, kieu=200)
    hoan_tat_hinh(gp, gl, a, a.thu_muc_ra, ten, "Scan rate (mV/s)", "(Ja − Jc)/2 (mA/cm²)", chu_thich=False,
                  x_max=cuc_dai(v), y_max=cuc_dai(y, y_fit))
    
    ecsa_val = float(kq["ECSA (cm2_ECSA / cm2_hinh_hoc)"].iloc[0])
    print(f"\n======== KẾT QUẢ ECSA ========")
    print(f"Cdl = {he_so:.4f} mF/cm2")
    print(f"ECSA = {ecsa_val:.4f} cm2")
    print(f"==============================\n")


# ====================== CHÍNH ======================
def main():
    ap = argparse.ArgumentParser()
    xl.them_tham_so_chung(ap)
    ap.add_argument("--template", default=None)
    ap.add_argument("--ten-du-an", default="dien_hoa.opju")
    ap.add_argument("--rong", type=int, default=1200)
    ap.add_argument("--co-chu", type=int, default=22, help="co chu mac dinh (so tren truc neu khong co --co-chu-so)")
    ap.add_argument("--co-chu-so", type=int, default=None, help="co chu so tren truc")
    ap.add_argument("--co-chu-td", type=int, default=None, help="co chu tieu de truc (mac dinh = co chu so)")
    ap.add_argument("--co-chu-ct", type=int, default=None, help="co chu chu thich (mac dinh = 85%% tieu de)")
    ap.add_argument("--vach-chinh-dai", type=float, default=None, help="chieu dai vach chia chinh (pt)")
    ap.add_argument("--vach-chinh-day", type=float, default=None, help="do day vach chinh (mac dinh = day khung)")
    ap.add_argument("--vach-phu-so", type=int, default=1, help="so vach phu giua 2 vach chinh (0 = khong co)")
    ap.add_argument("--vach-phu-dai", type=float, default=None, help="chieu dai vach phu (pt)")
    ap.add_argument("--vach-phu-day", type=float, default=None, help="do day vach phu (mac dinh = day khung)")
    ap.add_argument("--day-net", type=float, default=2.0)
    ap.add_argument("--day-khung", type=float, default=3.0)
    ap.add_argument("--le-max", type=float, default=0.5,
                    help="khoang cach tu du lieu lon nhat den dau truc, tinh theo buoc chia chinh")
    for ten in ("x-min", "x-max", "x-buoc", "y-min", "y-max", "y-buoc"):
        ap.add_argument("--" + ten, type=float, default=None)
    ap.add_argument("--khong-doi-khung", action="store_true",
                    help="khong dat lai kich thuoc/vi tri khung do thi (thu nghiem khi hinh Origin con gach tren chu)")
    ap.add_argument("--khong-chinh-chu", action="store_true",
                    help="khong chinh co chu tieu de/chu thich (dung de kiem tra loi gach tren chu)")
    ap.add_argument("--co-diem", type=float, default=8)
    ap.add_argument("--ti-le", type=float, default=1.28)
    ap.add_argument("--dong-origin", action="store_true")
    ap.add_argument("--tafel-qs", action="store_true", help="file dau vao la JSON diem Tafel tu Qs-LSV (tafel_qs.luu_diem_json): ve hinh Qs_Tafel")
    a = ap.parse_args()

    ds = xl.mo_rong_file(a.files)
    a.thu_muc_ra = os.path.abspath(a.thu_muc_ra or "origin_out")
    os.makedirs(a.thu_muc_ra, exist_ok=True)
    xl.khoi_dong_canh_bao(a)

    if getattr(op, "oext", False):
        op.set_show(True)
    phien_ban_origin()

    if getattr(a, "cdl_nhieu", False):
        ve_cdl_nhieu(a, ds[0])
        op.save(os.path.join(a.thu_muc_ra, a.ten_du_an))
        if a.dong_origin and getattr(op, "oext", False):
            op.exit()
        return
    if getattr(a, "tafel_qs", False):
        ve_tafel_qs(a, ds[0])
        op.save(os.path.join(a.thu_muc_ra, a.ten_du_an))
        if a.dong_origin and getattr(op, "oext", False):
            op.exit()
        return
    if getattr(a, "qs_tof", False):
        ve_qs_tof(a, ds)
        op.save(os.path.join(a.thu_muc_ra, a.ten_du_an))
        if a.dong_origin and getattr(op, "oext", False):
            op.exit()
        return

    muc = None
    if a.ecsa:
        ve_ecsa(ds, a)
    else:
        muc = [xl.nap_muc(p, a, k) for k, p in enumerate(ds)]
        xl.kiem_tra_cac_muc(muc, a)
        loai_set = set(m["loai"] for m in muc)
        for loai in loai_set:
            nhom = [m for m in muc if m["loai"] == loai]
            if not nhom:
                continue
            if loai in ("CV", "LSV"):
                ve_cv_lsv_chong(loai, nhom, a)
            elif loai == "TAFEL":
                ve_tafel_chong(nhom, a)
            elif loai == "EIS":
                ve_eis(nhom, "So_sanh_EIS", a)
            elif loai == "IT":
                ve_it_chong(nhom, a)

    if muc and getattr(a, "tof_cv", False):
        try:
            ve_tof(muc, a)
        except Exception as e:
            print(f"  (canh bao) khong ve duoc hinh TOF bang Origin: {e}")
    xl.ket_thuc(a, ds, muc)
    du_an = os.path.join(a.thu_muc_ra, a.ten_du_an)
    op.save(du_an)
    if a.dong_origin and getattr(op, "oext", False):
        op.exit()


if __name__ == "__main__":
    main()
