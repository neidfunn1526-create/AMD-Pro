"""Ngôn ngữ đánh dấu công thức gọn, xuất ra 2 dạng: phương trình Word (OMML) và HTML.

Cú pháp trong công thức:
  E_{ch}  chỉ số dưới      N_e^{0,22}  chỉ số trên (ghép được cả dưới + trên: K_{cd}^{dv})
  \\f{a}{b} phân số         \\p{...} ngoặc tròn co giãn      \\b{...} ngoặc vuông co giãn
  \\o{σ}   gạch ngang trên   \\t{chữ thường} chữ đứng nguyên văn     '  dấu phẩy trên (E')
Quy ước kiểu chữ: 1 chữ cái đứng riêng (E, h, k, β...) in nghiêng; cụm ≥ 2 chữ (ch, tb, max) và số in đứng.

Trong văn bản thường: đoạn nằm giữa hai dấu $...$ là công thức.
"""
import html

NBSP4 = "\u00a0" * 4

M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def _greek(c):
    return 0x370 <= ord(c) < 0x400


class _Parser:
    def __init__(self, s):
        self.s, self.i = s, 0

    def seq(self, stop=None):
        out = []
        s = self.s
        while self.i < len(s):
            c = s[self.i]
            if stop and c == stop:
                self.i += 1
                return out
            if c == "\\":
                out.append(self.cmd())
            elif c == "{":
                self.i += 1
                out.append(("grp", self.seq("}")))
            elif c in "_^":
                self.i += 1
                arg = self.arg()
                base = out.pop() if out else ("t", "", False)
                if c == "_":
                    out.append(("subsup", base[1], arg, base[2]) if base[0] == "sup" else ("sub", base, arg))
                else:
                    out.append(("subsup", base[1], base[2], arg) if base[0] == "sub" else ("sup", base, arg))
            elif c == "'":
                self.i += 1
                base = out.pop() if out else ("t", "", False)
                out.append(("sup", base, [("t", "′", False)]))
            else:
                out.append(self.atom())
        return out

    def atom(self):
        s, i = self.s, self.i
        c = s[i]
        if c.isalpha() and not _greek(c):
            j = i
            while j < len(s) and s[j].isalpha() and not _greek(s[j]):
                j += 1
            self.i = j
            return ("t", s[i:j], j - i == 1)
        if _greek(c):
            self.i += 1
            return ("t", c, True)
        if c == " ":
            j = i
            while j < len(s) and s[j] == " ":
                j += 1
            self.i = j
            return ("t", s[i:j], False)
        if c.isdigit():
            j = i
            while j < len(s) and (s[j].isdigit() or (s[j] in ",." and j + 1 < len(s) and s[j + 1].isdigit())):
                j += 1
            self.i = j
            return ("t", s[i:j], False)
        self.i += 1
        return ("t", c, False)

    def arg(self):
        if self.i < len(self.s) and self.s[self.i] == "{":
            self.i += 1
            return self.seq("}")
        if self.i < len(self.s) and self.s[self.i] == "\\":
            return [self.cmd()]
        return [self.atom()]

    def raw(self):
        assert self.s[self.i] == "{"
        depth, j = 0, self.i
        while j < len(self.s):
            if self.s[j] == "{":
                depth += 1
            elif self.s[j] == "}":
                depth -= 1
                if depth == 0:
                    break
            j += 1
        txt = self.s[self.i + 1:j]
        self.i = j + 1
        return txt

    def cmd(self):
        self.i += 1
        name = self.s[self.i]
        self.i += 1
        if name == "f":
            a = self.arg()
            b = self.arg()
            return ("frac", a, b)
        if name == "p":
            return ("par", self.arg(), "(", ")")
        if name == "b":
            return ("par", self.arg(), "[", "]")
        if name == "o":
            return ("bar", self.arg())
        if name == "t":
            return ("t", self.raw(), False)
        return ("t", name, False)      # \\, \\{ ... -> ký tự nguyên văn


def parse(s):
    return _Parser(s).seq()


# ------------------------------------------------------------------ OMML
def _x(s):
    return html.escape(s, quote=False)


def _run(text, italic, size, bold=False):
    sty = "" if italic and not bold else (f'<m:sty m:val="{"bi" if italic else "b"}"/>' if bold else '<m:sty m:val="p"/>')
    return (f'<m:r><m:rPr>{sty}</m:rPr><w:rPr><w:rFonts w:ascii="Cambria Math" w:hAnsi="Cambria Math"/>'
            f'<w:sz w:val="{size}"/><w:szCs w:val="{size}"/></w:rPr><m:t xml:space="preserve">{_x(text)}</m:t></m:r>')


def _om(nodes, size, bold):
    return "".join(_om1(n, size, bold) for n in nodes)


def _om1(n, size, bold):
    k = n[0]
    if k == "t":
        txt = n[1]
        if txt.strip() == "":          # Word tự giãn quanh dấu phép tính: bỏ 1 dấu cách, ≥2 dấu cách = khoảng em
            if len(txt) < 2:
                return ""
            return (f'<m:r><m:rPr><m:nor/></m:rPr><w:rPr><w:sz w:val="{size}"/></w:rPr>'
                    f'<m:t xml:space="preserve">{NBSP4}</m:t></m:r>')
        return _run(txt, n[2], size, bold)
    if k == "grp":
        return _om(n[1], size, bold)
    if k == "sub":
        return f"<m:sSub><m:e>{_om1(n[1], size, bold)}</m:e><m:sub>{_om(n[2], size, bold)}</m:sub></m:sSub>"
    if k == "sup":
        return f"<m:sSup><m:e>{_om1(n[1], size, bold)}</m:e><m:sup>{_om(n[2], size, bold)}</m:sup></m:sSup>"
    if k == "subsup":
        return (f"<m:sSubSup><m:e>{_om1(n[1], size, bold)}</m:e><m:sub>{_om(n[2], size, bold)}</m:sub>"
                f"<m:sup>{_om(n[3], size, bold)}</m:sup></m:sSubSup>")
    if k == "frac":
        return f"<m:f><m:num>{_om(n[1], size, bold)}</m:num><m:den>{_om(n[2], size, bold)}</m:den></m:f>"
    if k == "par":
        return (f'<m:d><m:dPr><m:begChr m:val="{n[2]}"/><m:endChr m:val="{n[3]}"/></m:dPr>'
                f"<m:e>{_om(n[1], size, bold)}</m:e></m:d>")
    if k == "bar":
        return f'<m:bar><m:barPr><m:pos m:val="top"/></m:barPr><m:e>{_om(n[1], size, bold)}</m:e></m:bar>'
    raise ValueError(k)


def omml(s, size_pt=13, bold=False):
    """Trả chuỗi <m:oMath> (có khai báo namespace) cho công thức s."""
    return (f'<m:oMath xmlns:m="{M_NS}" xmlns:w="{W_NS}">{_om(parse(s), int(size_pt * 2), bold)}</m:oMath>')


def omml_para(s, size_pt=13):
    return f'<m:oMathPara xmlns:m="{M_NS}" xmlns:w="{W_NS}">{omml(s, size_pt)}</m:oMathPara>'


# ------------------------------------------------------------------ HTML
def _ht(nodes):
    return "".join(_ht1(n) for n in nodes)


def _ht1(n):
    k = n[0]
    if k == "t":
        if n[1].strip() == "" and len(n[1]) >= 2:
            return "&emsp;&emsp;"
        t = _x(n[1])
        return f"<i>{t}</i>" if n[2] else t
    if k == "grp":
        return _ht(n[1])
    if k == "sub":
        return f"{_ht1(n[1])}<sub>{_ht(n[2])}</sub>"
    if k == "sup":
        return f"{_ht1(n[1])}<sup>{_ht(n[2])}</sup>"
    if k == "subsup":
        return f'{_ht1(n[1])}<span class="ss"><sup>{_ht(n[3])}</sup><sub>{_ht(n[2])}</sub></span>'
    if k == "frac":
        return f'<span class="fr"><span>{_ht(n[1])}</span><span>{_ht(n[2])}</span></span>'
    if k == "par":
        return f'<span class="dl">{n[2]}</span>{_ht(n[1])}<span class="dl">{n[3]}</span>'
    if k == "bar":
        return f'<span class="ov">{_ht(n[1])}</span>'
    raise ValueError(k)


def html_math(s):
    return f'<span class="m">{_ht(parse(s))}</span>'


def html_text(s):
    """Văn bản có xen $công thức$."""
    parts = s.split("$")
    return "".join(html_math(p) if i % 2 else _x(p) for i, p in enumerate(parts))
