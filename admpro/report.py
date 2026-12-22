"""Xuất file Word bài tập lớn: bìa -> số liệu -> Eyc -> từng phương án -> so sánh.

Nội dung các bước tính lấy từ present.build_model (dùng chung với trang web); công thức là phương trình Word thật (OMML).
"""
import io
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn
from docx.shared import Pt, Cm, RGBColor

import os
import tempfile

# Hệ thống tệp của môi trường serverless (Vercel…) chỉ ghi được vào thư mục tạm.
os.environ.setdefault("MPLCONFIGDIR", os.path.join(tempfile.gettempdir(), "admpro-mpl"))

import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from . import mathmark
from . import present

FONT = "Times New Roman"
BODY = 13


def set_cell_bg(cell, color):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), color)
    tcPr.append(shd)


def para_box(para, fill, border=None, left_only=False):
    pPr = para._p.get_or_add_pPr()
    if border:
        bdr = OxmlElement("w:pBdr")
        for side in (("left",) if left_only else ("top", "left", "bottom", "right")):
            el = OxmlElement(f"w:{side}")
            el.set(qn("w:val"), "single")
            el.set(qn("w:sz"), "18" if left_only else "8")
            el.set(qn("w:space"), "4")
            el.set(qn("w:color"), border)
            bdr.append(el)
        pPr.append(bdr)
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    pPr.append(shd)


def _fix_style_font(style, size, bold=True, italic=False):
    style.font.name = FONT
    style.font.size = Pt(size)
    style.font.bold = bold
    style.font.italic = italic
    style.font.color.rgb = RGBColor(0, 0, 0)
    rPr = style.element.get_or_add_rPr()
    rf = rPr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts")
        rPr.append(rf)
    for a in list(rf.attrib):
        if "Theme" in a:
            del rf.attrib[a]
    for a in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rf.set(qn(a), FONT)


class Doc:
    def __init__(self):
        self.d = Document()
        sec = self.d.sections[0]
        sec.page_height, sec.page_width = Cm(29.7), Cm(21.0)
        sec.left_margin, sec.right_margin = Cm(3.0), Cm(2.0)
        sec.top_margin, sec.bottom_margin = Cm(2.0), Cm(2.0)
        st = self.d.styles["Normal"]
        _fix_style_font(st, BODY, bold=False)
        st.paragraph_format.space_after = Pt(4)
        st.paragraph_format.line_spacing = 1.3
        for lvl, size, it, before, after in ((1, 14, False, 12, 6), (2, 13, False, 10, 4), (3, 13, True, 6, 3)):
            hs = self.d.styles[f"Heading {lvl}"]
            _fix_style_font(hs, size, bold=True, italic=it)
            hs.paragraph_format.space_before = Pt(before)
            hs.paragraph_format.space_after = Pt(after)
            hs.paragraph_format.keep_with_next = True
            hs.paragraph_format.line_spacing = 1.2
        self._footer_page_number()

    def _footer_page_number(self):
        fp = self.d.sections[0].footer.paragraphs[0]
        fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        fld = OxmlElement("w:fldSimple")
        fld.set(qn("w:instr"), "PAGE")
        r = OxmlElement("w:r")
        t = OxmlElement("w:t")
        t.text = "1"
        r.append(t)
        fld.append(r)
        fp._p.append(fld)
        self.d.sections[0].different_first_page_header_footer = True

    # -------------------------------------------------------------- văn bản có công thức xen
    def rich(self, para, s, size=BODY, bold=False, italic=False, color=None):
        for i, part in enumerate(s.split("$")):
            if not part:
                continue
            if i % 2:
                para._p.append(parse_xml(mathmark.omml(part, size, bold)))
            else:
                for j, line in enumerate(part.split("\n")):
                    if j:
                        para.add_run().add_break()
                    r = para.add_run(line)
                    r.bold, r.italic = bold, italic
                    r.font.size = Pt(size)
                    if color:
                        r.font.color.rgb = RGBColor(*color)
        return para

    def p(self, s="", bold=False, italic=False, size=BODY, align="j", indent=None, after=None, color=None):
        if "\n" in s and "$" not in s:      # mỗi dòng một đoạn, tránh giãn chữ khi căn đều
            for line in [x for x in s.split("\n") if x.strip()]:
                para = self.p(line, bold, italic, size, align, indent, after, color)
            return para
        para = self.d.add_paragraph()
        self.rich(para, s, size, bold, italic, color)
        para.alignment = {"c": WD_ALIGN_PARAGRAPH.CENTER, "j": WD_ALIGN_PARAGRAPH.JUSTIFY,
                          "l": WD_ALIGN_PARAGRAPH.LEFT}[align]
        if indent:
            para.paragraph_format.left_indent = Cm(indent)
        if after is not None:
            para.paragraph_format.space_after = Pt(after)
        return para

    def h(self, s, level):
        para = self.d.add_paragraph(style=f"Heading {level}")
        size = {1: 14, 2: 13, 3: 13}[level]
        self.rich(para, s, size, bold=True, italic=(level == 3))
        return para

    def eq(self, s, size=BODY):
        para = self.d.add_paragraph()
        para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pf = para.paragraph_format
        pf.space_before, pf.space_after = Pt(3), Pt(5)
        pf.keep_together = True
        para._p.append(parse_xml(mathmark.omml_para(s, size)))
        return para

    def res(self, s):
        para = self.eq(s)
        para.paragraph_format.left_indent = Cm(1.0)
        para.paragraph_format.right_indent = Cm(1.0)
        para_box(para, "EEF3FA", "4A6FA5", left_only=True)
        return para

    def check(self, ok, s):
        para = self.eq(s)
        para.paragraph_format.left_indent = Cm(0.5)
        para.paragraph_format.right_indent = Cm(0.5)
        para.paragraph_format.space_before = Pt(6)
        para.paragraph_format.space_after = Pt(10)
        para_box(para, "E8F5E9" if ok else "FDECEA", "2E7D32" if ok else "C62828")
        return para

    def concl(self, ok, s):
        para = self.p(s, bold=True, align="j", color=(0x1B, 0x5E, 0x20) if ok else (0xB7, 0x1C, 0x1C))
        para.paragraph_format.left_indent = Cm(0.3)
        para.paragraph_format.right_indent = Cm(0.3)
        para.paragraph_format.space_before = Pt(8)
        para_box(para, "E8F5E9" if ok else "FDECEA", "2E7D32" if ok else "C62828")
        return para

    def table(self, head, rows, widths=None, size=11, total=False):
        t = self.d.add_table(rows=1, cols=len(head))
        t.style = "Table Grid"
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        for i, htext in enumerate(head):
            c = t.rows[0].cells[i]
            self.rich(c.paragraphs[0], htext, size, bold=True)
            c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
            c.vertical_alignment = 1
            set_cell_bg(c, "DCE3ED")
        # lặp lại hàng tiêu đề khi bảng sang trang
        trPr = t.rows[0]._tr.get_or_add_trPr()
        th = OxmlElement("w:tblHeader")
        th.set(qn("w:val"), "true")
        trPr.append(th)
        for ri, row in enumerate(rows):
            cells = t.add_row().cells
            last = total and ri == len(rows) - 1
            for i, val in enumerate(row):
                para = cells[i].paragraphs[0]
                self.rich(para, str(val), size, bold=last or (str(val) in ("Không đạt",)),
                          color=(0xC6, 0x28, 0x28) if str(val) == "Không đạt" else None)
                para.alignment = WD_ALIGN_PARAGRAPH.LEFT if i == 0 else WD_ALIGN_PARAGRAPH.CENTER
                para.paragraph_format.space_after = Pt(1)
                para.paragraph_format.line_spacing = 1.1
                cells[i].vertical_alignment = 1
                if ri < len(rows) - 1 and len(rows) <= 20:
                    para.paragraph_format.keep_with_next = True   # giữ cả bảng trên một trang
                if last:
                    set_cell_bg(cells[i], "F2F2F2")
        if widths:
            for row in t.rows:
                for i, w in enumerate(widths):
                    row.cells[i].width = Cm(w)
        self.d.add_paragraph().paragraph_format.space_after = Pt(0)
        return t

    def img(self, buf, width_cm=12):
        self.d.add_picture(buf, width=Cm(width_cm))
        self.d.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER

    def pagebreak(self):
        self.d.add_page_break()

    def blocks(self, B):
        for b in B:
            k = b["k"]
            if k in ("h1", "h2", "h3"):
                self.h(b["s"], int(k[1]))
            elif k == "p":
                self.p(b["s"])
            elif k == "note":
                self.p(b["s"], italic=True, size=11)
            elif k == "eq":
                self.eq(b["s"])
            elif k == "res":
                self.res(b["s"])
            elif k == "check":
                self.check(b["ok"], b["s"])
            elif k == "concl":
                self.concl(b["ok"], b["s"])
            elif k == "table":
                self.table(b["head"], b["rows"], b.get("w"), b.get("size", 11), b.get("total", False))
            elif k == "fig":
                self.img(layer_figure(b["layers"], b["E0"]), 11.5)
            elif k == "pb":
                self.pagebreak()

    def save_bytes(self):
        b = io.BytesIO()
        self.d.save(b)
        return b.getvalue()


def layer_figure(layers_top_down, E0, soil_name="Nền đất"):
    plt.rcParams["font.family"] = ["Times New Roman", "Liberation Serif", "DejaVu Serif"]  # Linux: dùng DejaVu (có tiếng Việt)
    fig, ax = plt.subplots(figsize=(7.2, 0.55 * len(layers_top_down) + 2.0), dpi=150)
    y = 0.0
    colors = ["#bdbdbd", "#d9d9d9", "#e8d9b5", "#f0e6cf", "#cdd9e8", "#dfe7d2"]
    for i, L in enumerate(layers_top_down):
        hgt = max(L["h"], 4)  # chiều cao vẽ tối thiểu để đọc được chữ
        ax.add_patch(plt.Rectangle((0, -y - hgt), 10, hgt, facecolor=colors[i % len(colors)], edgecolor="black", lw=1.2))
        ax.text(-0.3, -y - hgt / 2, f"{L['h']:g} cm", ha="right", va="center", fontsize=11)
        ax.text(10.3, -y - hgt / 2, f"{L['name']}  (E = {L['Ev']:g} MPa)", ha="left", va="center", fontsize=11)
        y += hgt
    ax.add_patch(plt.Rectangle((0, -y - 6), 10, 6, facecolor="#c9a36b", edgecolor="black", lw=1.2, hatch="//"))
    ax.text(5, -y - 3, f"{soil_name}  E0 = {E0:g} MPa", ha="center", va="center", fontsize=11,
            bbox=dict(facecolor="white", edgecolor="none", pad=1.5))
    ax.set_xlim(-4, 25)
    ax.set_ylim(-y - 7, 1)
    ax.axis("off")
    buf = io.BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    return buf


def build(inp, tr, eyc, res, names=None):
    """inp: dữ liệu nhập; tr: giao thông; eyc: Eyc; res: kết quả từng PA (engine)."""
    model = present.build_model(inp, tr, eyc, res)
    D = Doc()
    info = inp["info"]
    # ---------------- bìa
    D.p(info.get("school", "TRƯỜNG ĐẠI HỌC GIAO THÔNG VẬN TẢI"), bold=True, size=15, align="c", after=0)
    D.p(info.get("campus", "PHÂN HIỆU TẠI TP. HỒ CHÍ MINH"), bold=True, size=15, align="c")
    D.p("---o0o---", align="c")
    for _ in range(5):
        D.p("")
    D.p("BÀI TẬP LỚN", bold=True, size=20, align="c", after=2)
    D.p(info.get("title", "CƠ SỞ THIẾT KẾ NỀN MẶT ĐƯỜNG Ô TÔ"), bold=True, size=20, align="c")
    for _ in range(6):
        D.p("")
    for k, v in (("GVHD", info.get("gvhd", "")), ("SVTH", info.get("svth", "")),
                 ("LỚP", info.get("lop", "")), ("MSSV", info.get("mssv", ""))):
        D.p(f"{k}\t: {v}", size=14, indent=4.5, align="l")
    D.pagebreak()

    D.blocks(model["traffic"])
    D.blocks(model["eyc"])
    for a in model["alts"]:
        D.pagebreak()
        D.blocks(a["intro"])
        for ck in a["checks"]:
            D.blocks(ck["blocks"])
        D.blocks(a["outro"])
    D.pagebreak()
    D.blocks(model["compare"])
    return D.save_bytes()
