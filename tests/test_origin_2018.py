"""Kiểm thử lớp tương thích Origin 2018 bằng đối tượng COM GIẢ (ghi lại lệnh LabTalk). Không thay thế việc thử trên Origin 2018 thật."""
import os
import re
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import origin_2018 as o


class AppGia:
    def __init__(self):
        self.lenh, self.put, self.n_book, self.n_graph = [], [], 0, 0
        self.Visible = 0
        self.nlayers = 1
        self.tu_choi = None

    def Execute(self, s):
        if self.tu_choi and re.search(self.tu_choi, s):
            return False
        self.lenh.append(s)
        if "newbook" in s:
            self.n_book += 1
            self.ten = f"Book{self.n_book}"
        if "win -t plot" in s:
            self.n_graph += 1
            self.ten = f"Graph{self.n_graph}"
        return True

    def GetLTStr(self, ten):
        return getattr(self, "ten", "Book1") if ten == "%H" else "Legend text"

    def GetLTVar(self, ten):
        return 9.5

    def PutWorksheet(self, ten, bang, r, c):
        self.put.append((ten, len(bang), len(bang[0]) if bang else 0, c))
        return True

    def Exit(self):
        self.da_thoat = True


class TestOrigin2018(unittest.TestCase):
    def setUp(self):
        self.app = AppGia()
        o.dat_app(self.app)
        o.LOI_LENH.clear()

    def test_phien_ban(self):
        self.assertEqual(o.lt_float("@V"), 9.5)

    def test_so_du_lieu_va_cot(self):
        b = o.new_book("w")
        b.lname = "EIS"
        w = b[0]
        w.from_list(0, [1.0, 2.0, float("nan")], lname="Z'", units="ohm", comments="mau 1", axis="X")
        w.from_list(1, [3.0, 4.0, 5.0], lname="Y", axis="Y")
        self.assertEqual(self.app.put[0], ("[Book1]1", 3, 1, 0))
        txt = " ".join(self.app.lenh)
        self.assertIn('page.longname$ = "EIS"', txt)
        self.assertIn("wks.col1.type = 4", txt)
        self.assertIn("wks.col2.type = 1", txt)
        self.assertIn('wks.col1.unit$ = "ohm"', txt)

    def test_ve_do_thi_day_du(self):
        b = o.new_book("w")
        w = b[0]
        w.from_list(0, [1, 2, 3], axis="X")
        w.from_list(1, [1, 4, 9], axis="Y")
        g = o.new_graph(lname="G", template="line")
        gl = g[0]
        p = gl.add_plot(w, coly="B", colx="A", type=202)
        p.color = "#d62728"
        p.set_cmd("-w 1000")
        p.symbol_size = 8
        gl.rescale()
        gl.axis("x").title = "Z' (Ω)"
        gl.axis("y").scale = "log10"
        gl.set_xlim(begin=0, end=10, step=2)
        o_ = gl.label("Legend")
        o_.set_int("fsize", 18)
        o_.text = "\\l(1) a\n\\l(2) b"
        gl.add_label("txt", 0.1, 0.9)
        v = gl.get_float("x.from")
        self.assertEqual(v, 9.5)
        out = os.path.join(tempfile.mkdtemp(), "h.png")
        g.save_fig(out, width=1200)
        txt = "\n".join(self.app.lenh)
        self.assertIn("plotxy iy:=[Book1]1!(1,2) plot:=202 ogl:=[Graph1]1!;", txt)
        self.assertIn("set [Graph1]1!1 -c color(214,39,40);", txt)
        self.assertIn("layer -a;", txt)
        self.assertIn('label -xb "Z\' (Ω)";', txt)
        self.assertIn("layer.y.type = 2;", txt)
        self.assertIn("layer.x.from = 0.0;", txt)
        self.assertIn("Legend.fsize = 18;", txt)
        self.assertIn("char(10)", txt)
        self.assertIn("expGraph type:=png", txt)
        self.assertIn("tr1.width:=1200", txt)

    def test_lenh_bi_tu_choi_bao_loi(self):
        self.app.tu_choi = "layer.x.showAxes"
        g = o.new_graph(template="line")
        with self.assertRaises(RuntimeError):
            g[0].lt_exec("layer.x.showAxes=3;")
        self.assertTrue(o.LOI_LENH)

    def test_luu_thu_opju_roi_opj(self):
        self.app.tu_choi = r"\.opju"
        p = o.save(os.path.join(tempfile.mkdtemp(), "x"))
        self.assertTrue(p.endswith(".opj"))

    def test_chay_ve_origin_end_to_end(self):
        """Chạy main() của ve_origin với file EIS mẫu qua lớp Origin 2018 giả."""
        import mau_du_lieu
        import ve_origin as vo
        d = tempfile.mkdtemp()
        f1 = os.path.join(d, "mau_EIS.txt")
        mau_du_lieu.tao_eis(f1)
        os.environ["ECHEM_ORIGIN_CU"] = "1"
        vo._OriginLuoi._that = None
        vo.CHE_DO_CU = False
        argv = sys.argv
        sys.argv = ["ve_origin.py", f1, "--thu-muc-ra", os.path.join(d, "ra"), "--khong-canh-bao"]
        try:
            vo.main()
        finally:
            sys.argv = argv
            os.environ.pop("ECHEM_ORIGIN_CU", None)
            vo._OriginLuoi._that = None
        txt = "\n".join(self.app.lenh)
        self.assertTrue(vo.CHE_DO_CU)
        self.assertIn("plotxy", txt)
        self.assertIn("expGraph", txt)
        self.assertIn("save ", txt)
        self.assertTrue(self.app.put)


if __name__ == "__main__":
    unittest.main()


class TestCauPowerShell(unittest.TestCase):
    def test_giao_thuc_dong_json(self):
        import subprocess
        app = o.CauPowerShell([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "fake_ps.py")])
        self.assertTrue(app.Execute('win -t plot line;'))
        self.assertEqual(app.GetLTStr("%H"), "Book1")
        self.assertEqual(app.GetLTVar("@V"), 9.5)
        self.assertEqual(app.PutWorksheet("[Book1]1", ((1.0, 2.0), (3.0, float("nan"))), 0, 0), 2)
        app.Visible = 1
        app.Exit()

    def test_kich_ban_ps_co_cac_lenh(self):
        for k in ("Origin.ApplicationSI", "'exec'", "'put'", "'str'", "'var'", "PutWorksheet", "UTF8Encoding"):
            self.assertIn(k, o.KICH_BAN_PS)
