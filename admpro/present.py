"""Trình bày các bước tính thành danh sách khối (dùng chung cho file Word và trang web).

Khối: dict k = h1|h2|h3|p|note|eq|res|table|check|fig|pb.  Chuỗi dùng cú pháp của mathmark
(văn bản: $...$ là công thức; khối eq/res: cả chuỗi là công thức).
"""
from . import mathmark as _mathmark


def F(x, nd=2):
    if x is None:
        return "–"
    return f"{x:.{nd}f}".replace(".", ",")


def G(x):
    """Số gọn: 6 -> '6', 0.6 -> '0,6'."""
    return f"{x:g}".replace(".", ",")


def SCI(x, nd=2):
    m, e = f"{x:.{nd}e}".split("e")
    return "%s·10^{%d}" % (m.replace(".", ","), int(e))


def NEG(x, nd):
    """Số âm đặt trong ngoặc khi đứng sau dấu cộng."""
    return ("(%s)" % F(x, nd)) if x < 0 else F(x, nd)


def h1(s): return dict(k="h1", s=s)
def h2(s): return dict(k="h2", s=s)
def h3(s): return dict(k="h3", s=s)
def p(s): return dict(k="p", s=s)
def note(s): return dict(k="note", s=s)
def eq(s): return dict(k="eq", s=s)
def res(s): return dict(k="res", s=s)
def check(ok, s): return dict(k="check", ok=bool(ok), s=s)
def concl(ok, s): return dict(k="concl", ok=bool(ok), s=s)


def table(head, rows, w=None, size=11, total=False):
    return dict(k="table", head=head, rows=rows, w=w, size=size, total=total)


def verdict(ok):
    return r"\t{ĐẠT}" if ok else r"\t{KHÔNG ĐẠT}"


# ------------------------------------------------------------------ giao thông, Eyc
def traffic_blocks(inp, tr):
    pj = inp["project"]
    B = [h1("I. SỐ LIỆU BAN ĐẦU")]
    B.append(p(pj.get("brief") or (
        "Thiết kế sơ bộ kết cấu áo đường mềm cho tuyến đường %s%s. Thời hạn thiết kế %d năm, hệ số tăng trưởng xe "
        "trung bình năm q = %s %%/năm. Tiêu chuẩn áp dụng: TCCS 38:2022/TCĐBVN."
        % (pj["road_class"], (", " + pj["lanes_text"]) if pj.get("lanes_text") else "", pj["years"], G(pj["q"] * 100)))))

    B.append(h2("1. Thành phần xe dự báo ở năm cuối thời hạn thiết kế"))
    rows = []
    for v in inp["vehicles"]:
        rows.append([v["name"], F(v["Pf"], 1) if v.get("Pf") else "–", F(v["Pr"], 1) if v.get("Pr") else "–",
                     str(v.get("n_rear") or 1) if v.get("Pr") else "–", v.get("wheel") or "–",
                     F(v["spacing"], 1) if v.get("spacing") else "–", G(v["n"])])
    B.append(table(["Loại xe", "Trục trước $P_i$ (kN)", "Trục sau $P_i$ (kN)", "Số trục sau", "Cụm bánh trục sau",
                    "Khoảng cách trục sau (m)", "$n_i$ (xe/ngđ)"], rows, w=[3.4, 2.0, 2.0, 1.5, 2.6, 2.1, 2.4], size=10))

    pv = [v for v in inp["vehicles"] if str(v.get("pct") or "").strip() not in ("", "None")]
    if pv and len(pv) == len(inp["vehicles"]):
        Ntot = sum(v["n"] for v in inp["vehicles"])
        B.append(p("Lưu lượng xe ở năm cuối thời hạn thiết kế N = %s xe/ngđ; lượng xe từng loại tính theo thành phần $p_i$ (%%):" % G(round(Ntot, 2))))
        B.append(eq(r"n_i = N·\f{p_i}{100}"))
        B.append(table(["Loại xe", "Thành phần $p_i$ (%)", "$n_i$ (xe/ngđ)"],
                       [[v["name"], G(float(str(v["pct"]).replace(",", "."))),
                         "%s × %s / 100 = %s" % (G(round(Ntot, 2)), G(float(str(v["pct"]).replace(",", "."))), G(v["n"]))] for v in inp["vehicles"]],
                       w=[5.0, 3.0, 6.0], size=11))
    from . import engine
    rc = engine.classify_road([v for v in inp["vehicles"] if v.get("n")], pj.get("terrain") or "dong_bang")
    B.append(h2("2. Quy đổi lưu lượng ra xe con và chọn cấp đường"))
    B.append(p("Theo TCVN 4054:2005, địa hình %s, hệ số quy đổi ra xe con lấy theo Bảng 2:" % rc["terrain_text"].lower()))
    B.append(eq(r"N_{\t{qđ}} = ∑a_i·n_i"))
    rows = [[r["name"], r["kind_text"], G(round(r["n"], 2)), G(r["a"]), F(r["nqd"], 1)] for r in rc["rows"]]
    rows.append(["Tổng cộng", "", G(round(sum(r["n"] for r in rc["rows"]), 2)), "", F(rc["Nqd"], 1)])
    B.append(table(["Loại xe", "Nhóm xe quy đổi", "$n_i$ (xe/ngđ)", "$a_i$", "$a_i·n_i$ (xcqđ/ngđ)"], rows,
                   w=[3.6, 5.2, 2.4, 1.4, 3.4], size=10, total=True))
    B.append(res(r"N_{\t{qđ}} = %s \t{ xcqđ/ngđ}" % F(rc["Nqd"], 1)))
    lim_txt = ("> %s xcqđ/ngđ" % G(rc["lim"])) if rc["lim"] else "≤ 200 xcqđ/ngđ"
    sp = "%s km/h" % rc["V"]
    B.append(p("Lưu lượng %s nên chọn đường %s (Bảng 3, TCVN 4054:2005); địa hình %s: tốc độ thiết kế $V_{tk}$ = %s "
               "(Bảng 4); số làn xe %d (Bảng 6). Chọn mặt đường cấp cao %s, mô đun đàn hồi yêu cầu tối thiểu "
               "$E_{yc}^{min}$ = %s MPa (Bảng 10, TCCS 38)."
               % (lim_txt, rc["cls"], rc["terrain_text"].lower(), sp, rc["lanes"], rc["surface"],
                  G(rc["emin"]) if rc["emin"] else "–")))
    if pj["road_class"] != rc["cls"]:
        B.append(note("Ghi chú: bài tính chọn %s, tầng mặt %s theo yêu cầu thiết kế." % (pj["road_class"], pj["surface"])))
    B.append(h2("3. Tải trọng tính toán"))
    B.append(p("Tải trọng trục tiêu chuẩn $P_{tt}$ = %s kN; áp lực tính toán $p$ = %s MPa; đường kính vệt bánh "
               "$D$ = %s cm (Bảng 6, TCCS 38)." % (G(tr["P_tt"]), G(pj["p"]), G(pj["D"]))))

    B.append(h2("4. Quy đổi số trục xe về số trục tiêu chuẩn %s kN" % G(tr["P_tt"])))
    B.append(p("Theo biểu thức (1) TCCS 38:"))
    B.append(eq(r"N = ∑ C_1·C_2·n_i·\p{\f{P_i}{P_{tt}}}^{4,4}"))
    B.append(p("trong đó: $C_1 = 1 + 1,2·(m − 1)$, m là số trục của cụm trục; $C_2$ = 6,4 với trục trước và cụm bánh "
               "đơn, $C_2$ = 1,0 với cụm bánh đôi, $C_2$ = 0,38 với cụm 4 bánh. Trục có $P_i$ < 25 kN không xét; các "
               "trục sau cách nhau ≥ 3 m tính như các trục riêng."))
    rows = []
    for r in tr["rows"]:
        rows.append([r["vehicle"], r["axle"], F(r["P"], 1), F(r["C1"], 1), F(r["C2"], 2), G(r["n"]),
                     "không xét" if r["ignored"] else F(r["N"], 2)])
    rows.append(["Tổng cộng", "", "", "", "", "", F(tr["Ntk"], 2)])
    B.append(table(["Loại xe", "Trục", "$P_i$ (kN)", "$C_1$", "$C_2$", "$n_i$", "$N_i$ (trục/ngđ)"], rows,
                   w=[3.8, 2.2, 1.8, 1.4, 1.4, 1.6, 3.0], size=10, total=True))
    B.append(res(r"N_{tk} = ∑N_i = %s \t{ trục/ngày đêm (cả 2 chiều)}" % F(tr["Ntk"], 2)))

    B.append(h2("5. Số trục tiêu chuẩn tính toán trên một làn xe"))
    if pj.get("fL_text"):
        B.append(p(pj["fL_text"]))
    B.append(eq(r"N_{tt} = N_{tk}·f_L = %s × %s = %s \t{ trục/làn.ngđ}" % (F(tr["Ntk"], 2), F(tr["fL"], 2), F(tr["Ntt"], 2))))

    q, t = tr["q"], tr["years"]
    B.append(h2("6. Số trục tiêu chuẩn tích lũy trong thời hạn thiết kế %d năm" % t))
    B.append(eq(r"N_e = \f{\p{1 + q}^t − 1}{q·\p{1 + q}^{t − 1}}·365·N_{tt}"))
    B.append(eq(r"N_e = \f{\p{1 + %s}^{%d} − 1}{%s·\p{1 + %s}^{%d}} × 365 × %s = %s \t{ trục}"
                % (G(q), t, G(q), G(q), t - 1, F(tr["Ntt"], 2), SCI(tr["Ne"]))))
    return B


def eyc_blocks(inp, tr, eyc):
    pj = inp["project"]
    B = [h1("II. MÔ ĐUN ĐÀN HỒI YÊU CẦU")]
    if eyc["lo"] is not None:
        B.append(p("Với $N_{tt}$ = %s trục/làn.ngđ, tầng mặt cấp cao %s, tải trọng %s kN: tra Bảng 9 TCCS 38, nội suy "
                   "tuyến tính giữa $N_{tt}$ = %s ($E_{yc}$ = %s MPa) và $N_{tt}$ = %s ($E_{yc}$ = %s MPa):"
                   % (F(tr["Ntt"], 2), pj["surface"], G(tr["P_tt"]), eyc["lo"], eyc["tab_lo"], eyc["hi"], eyc["tab_hi"])))
        B.append(eq(r"E_{yc} = %s + \f{\p{%s − %s}·\p{%s − %s}}{%s − %s} = %s \t{ MPa}"
                    % (eyc["tab_lo"], eyc["tab_hi"], eyc["tab_lo"], F(tr["Ntt"], 2), eyc["lo"], eyc["hi"], eyc["lo"],
                       F(eyc["table_value"], 2))))
    else:
        B.append(p("Tra Bảng 9 TCCS 38: $E_{yc}$ = %s MPa (%s)." % (F(eyc["table_value"], 2), eyc.get("note", ""))))
    if eyc["emin"]:
        B.append(p("Trị số tối thiểu theo Bảng 10 (%s, tầng mặt cấp cao %s): $E_{yc}^{min}$ = %s MPa."
                   % (pj["road_class"], pj["surface"], G(eyc["emin"]))))
        B.append(res(r"E_{yc} = \t{max}\p{%s; %s} = %s \t{ MPa}" % (F(eyc["table_value"], 2), G(eyc["emin"]), F(eyc["Eyc"], 2))))
    else:
        B.append(res(r"E_{yc} = %s \t{ MPa}" % F(eyc["Eyc"], 2)))
    return B


# ------------------------------------------------------------------ đổi tầng (dùng chung)
def reduce_blocks(eqr, names, Elabel, D, E0, ratio_sym, ratio_fig):
    """eqr: kết quả engine.equivalent; names: tên lớp từ dưới lên."""
    if eqr.get("single"):
        B = [p("Chỉ có 1 lớp (%s, E = %s MPa, h = %s cm) nằm trên nền đất nên hệ đã là hệ 2 lớp: không phải đổi tầng "
               "và không nhân hệ số β, lấy trực tiếp:" % (names[0] if names else "lớp 1", G(eqr["Etb_p"]), G(eqr["H"]))),
             res(r"E_{tb} = %s \t{ MPa};   H = %s \t{ cm}" % (G(eqr["Etb_dc"]), G(eqr["H"])))]
        B.append(p("Tra Hình 2 với $E_0/E_{tb}$ và $H/D$:"))
        B.append(eq(r"\f{E_0}{E_{tb}} = \f{%s}{%s} = %s;   \f{H}{D} = \f{%s}{%s} = %s  ⇒  \f{%s}{E_{tb}} = %s"
                    % (G(E0), G(eqr["Etb_dc"]), F(eqr["a"], 3), G(eqr["H"]), G(D), F(eqr["hd"], 3), ratio_sym, F(eqr["ratio"], 3))))
        B.append(res(r"%s = %s × %s = %s \t{ MPa}" % (ratio_sym, F(eqr["ratio"], 3), G(eqr["Etb_dc"]), F(eqr["Ech"], 2))))
        return B
    B = [p("Đổi lần lượt 2 lớp một từ dưới lên theo biểu thức (5), với $k = h_2/h_1$; $t = E_2/E_1$:")]
    B.append(eq(r"E'_{tb} = E_1·\b{\f{1 + k·t^{1/3}}{1 + k}}^3"))
    rows = []
    for i, s in enumerate(eqr["steps"]):
        nm = names[i] if i < len(names) else f"Lớp {i+1}"
        if i == 0:
            rows.append([nm, G(s["E"]), G(s["h"]), "–", "–", G(s["H"]), F(s["Etb"], 2)])
        else:
            rows.append([nm, G(s["E"]), G(s["h"]), F(s["t"], 3), F(s["k"], 3), G(s["H"]), F(s["Etb"], 2)])
    B.append(table(["Lớp vật liệu (từ dưới lên)", "$E_i$ (MPa)", "$h_i$ (cm)", "$t$", "$k$", "$H$ (cm)", "$E'_{tb}$ (MPa)"],
                   rows, w=[5.6, 1.8, 1.6, 1.6, 1.6, 1.6, 2.2], size=10))
    B.append(p("Xét hệ số điều chỉnh β theo tỉ số H/D (Bảng 11%s):" % (", H/D > 2: β = 1,114·(H/D)^0,12" if eqr["hd"] > 2 else "")))
    B.append(eq(r"\f{H}{D} = \f{%s}{%s} = %s  ⇒  β = %s" % (G(eqr["H"]), G(D), F(eqr["hd"], 3), F(eqr["beta"], 3))))
    raw = eqr["beta"] * eqr["Etb_p"]
    if raw > eqr["Etb_dc"] + 1e-6:
        B.append(eq(r"β·E'_{tb} = %s × %s = %s \t{ MPa}" % (F(eqr["beta"], 3), F(eqr["Etb_p"], 2), F(raw, 2))))
        B.append(p("Giá trị này lớn hơn mô đun lớn nhất của các lớp được đổi ($E_{max}$ = %s MPa), nên theo chú thích "
                   "Bảng 11 lấy:" % G(eqr["Etb_dc"])))
        B.append(res(r"E_{tb}^{dc} = %s \t{ MPa}" % G(eqr["Etb_dc"])))
    else:
        B.append(res(r"E_{tb}^{dc} = β·E'_{tb} = %s × %s = %s \t{ MPa}" % (F(eqr["beta"], 3), F(eqr["Etb_p"], 2), F(eqr["Etb_dc"], 2))))
    src = "biểu thức E.1, vì H/D > 2" if eqr["hd"] > 2 else ratio_fig
    B.append(p("Tra %s với $E_0/E_{tb}^{dc}$ và $H/D$:" % src))
    B.append(eq(r"\f{E_0}{E_{tb}^{dc}} = \f{%s}{%s} = %s;   \f{H}{D} = %s  ⇒  \f{%s}{E_{tb}^{dc}} = %s"
                % (G(E0), F(eqr["Etb_dc"], 2), F(eqr["a"], 3), F(eqr["hd"], 3), ratio_sym, F(eqr["ratio"], 3))))
    B.append(res(r"%s = %s × %s = %s \t{ MPa}" % (ratio_sym, F(eqr["ratio"], 3), F(eqr["Etb_dc"], 2), F(eqr["Ech"], 2))))
    return B


def pct(r):
    return ("dự trữ %s %%" % F((r - 1) * 100, 1)) if r >= 1 else ("thiếu %s %%" % F((1 - r) * 100, 1))


K1_FORM = {"btn1": ("11,11", "0,22"), "btn2": ("11,11", "0,22"), "da_vc": ("2,86", "0,11"), "dat_vc": ("2,22", "0,11")}


# ------------------------------------------------------------------ một phương án
def alt_blocks(idx, alt, r, inp, tr, eyc):
    """Trả dict: intro (khối), checks (list {key,title,short,lhs,rhs,ok,ratio,blocks}), outro."""
    pj = inp["project"]
    D, E0, pp = pj["D"], pj["E0"], pj["p"]
    td = alt["layers"]                 # trên → dưới
    bu = list(reversed(td))            # dưới → trên
    names_bu = [L["name"] for L in bu]
    intro = [h1("III.%d. %s" % (idx, alt["name"].upper())), dict(k="fig", layers=td, E0=E0)]
    intro.append(table(["Lớp kết cấu (từ trên xuống)", "h (cm)", "E võng (MPa)", "E trượt (MPa)", "E kéo uốn (MPa)", "$R_{ku}$ (MPa)"],
                       [[L["name"], G(L["h"]), G(L["Ev"]), G(L["Et"]), G(L["Eku"]),
                         F(L["Rku"], 2) if L.get("ku_type", "none") != "none" else "–"] for L in td],
                       w=[5.6, 1.6, 2.2, 2.2, 2.4, 2.0]))
    d, s = r["deflection"], r["shear"]
    intro.append(p("Nền đất: $E_0$ = %s MPa; c = %s MPa; φ = %s°. Độ tin cậy thiết kế %s ⇒ hệ số cường độ (Bảng 8): "
                   "$K_{cd}^{dv}$ = %s; $K_{cd}^{tr}$ = $K_{cd}^{ku}$ = %s."
                   % (G(E0), G(pj["c"]), G(pj["phi"]), F(pj["reliability"], 2), F(d["Kdv"], 2), F(s["Kku"], 2))))
    checks = []

    # 1. độ võng
    e = d["eq"]
    B = [h2("1. Kiểm tra cường độ chung theo tiêu chuẩn độ võng đàn hồi"),
         p("Điều kiện (biểu thức 4):"), eq(r"E_{ch} ≥ K_{cd}^{dv}·E_{yc}"),
         p("Mô đun đàn hồi các lớp lấy ở nhiệt độ tính toán 30°C (cột “E võng”)."),
         h3("a) Mô đun đàn hồi chung của kết cấu")]
    B += reduce_blocks(e, names_bu, "Ev", D, E0, "E_{ch}", "Hình 2")
    B += [h3("b) Kiểm tra"),
          eq(r"K_{cd}^{dv}·E_{yc} = %s × %s = %s \t{ MPa}" % (F(d["Kdv"], 2), F(d["Eyc"], 2), F(d["need"], 2))),
          check(d["ok"], r"E_{ch} = %s \t{ MPa} %s K_{cd}^{dv}·E_{yc} = %s \t{ MPa}  ⇒  %s" %
                (F(e["Ech"], 2), "≥" if d["ok"] else "<", F(d["need"], 2), verdict(d["ok"])))]
    checks.append(dict(key="dv", title="Độ võng đàn hồi", lhs=r"E_{ch} = %s \t{ MPa}" % F(e["Ech"], 2),
                       rhs=r"K_{cd}^{dv}·E_{yc} = %s \t{ MPa}" % F(d["need"], 2), ok=d["ok"], ratio=d["ratio"], blocks=B,
                       cond=r"E_{ch} ≥ K_{cd}^{dv}·E_{yc}", vL=F(e["Ech"], 2), vR=F(d["need"], 2), unit="MPa"))

    # 2. cắt trượt
    e = s["eq"]
    B = [h2("2. Kiểm tra cường độ theo tiêu chuẩn chịu cắt trượt trong nền đất"),
         p("Điều kiện (biểu thức 6):"), eq(r"τ_{ax} + τ_{av} ≤ \f{C_{tt}}{K_{cd}^{tr}}"),
         p("Mô đun E các lớp lấy theo cột “tính về trượt” (Bảng C.1, như ví dụ D.1 TCCS 38)."),
         h3("a) Mô đun đàn hồi trung bình của các lớp áo đường")]
    eB = reduce_blocks(e, names_bu, "Et", D, E0, "E_{ch}", "Hình 2")
    B += eB[:-3]          # chỉ cần tới E_tb(đc), không cần Ech
    B += [h3("b) Ứng suất cắt hoạt động do tải trọng bánh xe $τ_{ax}$"),
          eq(r"\f{E_1}{E_2} = \f{E_{tb}^{dc}}{E_0} = \f{%s}{%s} = %s;   \f{H}{D} = %s;   φ = %s°"
             % (F(e["Etb_dc"], 2), G(E0), F(s["e1e2"], 2), F(e["hd"], 3), G(s["phi"]))),
          p("Tra Hình 4 (tính số theo hệ 2 lớp, μ₁ = 0,25; μ₂ = 0,35):"),
          eq(r"\f{τ_{ax}}{p} = %s  ⇒  τ_{ax} = %s × %s = %s \t{ MPa}" % (F(s["taup"], 4), F(s["taup"], 4), G(pp), F(s["tax"], 5))),
          h3("c) Ứng suất cắt hoạt động do trọng lượng bản thân các lớp $τ_{av}$"),
          p("Tra Hình 6 với φ = %s° và tổng bề dày áo đường H = %s cm:" % (G(s["phi"]), G(e["H"]))),
          eq(r"τ_{av} = %s \t{ MPa}" % F(s["tav"], 5)),
          h3("d) Lực dính tính toán của đất nền"),
          eq(r"C_{tt} = c·K_1·K_2·K_3 = %s × %s × %s × %s = %s \t{ MPa}" % (G(s["c"]), G(s["K1"]), G(s["K2"]), G(s["K3"]), F(s["Ctt"], 4))),
          p("với $K_1$ = 0,6 (tải trọng động); $K_2$ = %s (Bảng 12, $N_{tt}$ = %s trục/làn.ngđ); $K_3$ = %s (theo loại đất nền)."
            % (G(s["K2"]), F(tr["Ntt"], 0), G(s["K3"]))),
          h3("e) Kiểm tra"),
          eq(r"τ_{ax} + τ_{av} = %s + %s = %s \t{ MPa}" % (F(s["tax"], 5), NEG(s["tav"], 5), F(s["lhs"], 5))),
          eq(r"\f{C_{tt}}{K_{cd}^{tr}} = \f{%s}{%s} = %s \t{ MPa}" % (F(s["Ctt"], 4), F(s["Kku"], 2), F(s["rhs"], 4))),
          check(s["ok"], r"τ_{ax} + τ_{av} = %s \t{ MPa} %s \f{C_{tt}}{K_{cd}^{tr}} = %s \t{ MPa}  ⇒  %s"
                % (F(s["lhs"], 5), "≤" if s["ok"] else ">", F(s["rhs"], 4), verdict(s["ok"])))]
    checks.append(dict(key="tr", title="Cắt trượt trong nền đất", lhs=r"τ_{ax} + τ_{av} = %s \t{ MPa}" % F(s["lhs"], 5),
                       rhs=r"C_{tt}/K_{cd}^{tr} = %s \t{ MPa}" % F(s["rhs"], 4), ok=s["ok"], ratio=s["ratio"], blocks=B,
                       cond=r"τ_{ax} + τ_{av} ≤ C_{tt}/K_{cd}^{tr}", vL=F(s["lhs"], 5), vR=F(s["rhs"], 4), unit="MPa"))

    # 2'. cắt trượt trong lớp vật liệu kém dính
    for j, sl in enumerate(r.get("shear_layers", [])[::-1], start=1):
        i = sl["index"]
        above = bu[i + 1:]
        B = [h2("2.%d. Kiểm tra cắt trượt trong lớp vật liệu kém dính: %s" % (j, sl["name"])),
             p("Theo 9.3.2 TCCS 38: $E_1$ là mô đun trung bình $E_{tb}$ của các lớp nằm trên lớp đang xét, $E_2$ là mô đun "
               "đàn hồi chung $E_{ch}$ trên mặt lớp đó; c, φ lấy theo lớp đang xét (c = %s MPa; φ = %s°). "
               "Mô đun lấy theo cột “E trượt”." % (G(sl["c"]), G(sl["phi"]))),
             h3("a) Mô đun trung bình các lớp phía trên $E_1$")]
        if sl["single"]:
            B.append(p("Phía trên chỉ có 1 lớp (%s): $E_1$ = %s MPa; H = %s cm (không nhân β)." % (above[0]["name"], G(sl["E1"]), G(sl["H"]))))
        else:
            rows = []
            for k, st in enumerate(sl["steps_a"]):
                nm = above[k]["name"]
                rows.append([nm, G(st["E"]), G(st["h"]), "–" if k == 0 else F(st["t"], 3), "–" if k == 0 else F(st["k"], 3),
                             G(st["H"]), F(st["Etb"], 2)])
            B.append(table(["Lớp phía trên (từ dưới lên)", "$E_i$ (MPa)", "$h_i$ (cm)", "$t$", "$k$", "$H$ (cm)", "$E'_{tb}$ (MPa)"],
                           rows, w=[5.6, 1.8, 1.6, 1.6, 1.6, 1.6, 2.2], size=10))
            raw = sl["beta"] * sl["Etb_p"]
            B.append(eq(r"\f{H}{D} = \f{%s}{%s} = %s  ⇒  β = %s" % (G(sl["H"]), G(D), F(sl["hd"], 3), F(sl["beta"], 3))))
            if raw > sl["E1"] + 1e-6:
                B.append(p("$β·E'_{tb}$ = %s MPa lớn hơn mô đun lớn nhất của các lớp phía trên nên theo chú thích Bảng 11 lấy:" % F(raw, 2)))
                B.append(res(r"E_1 = %s \t{ MPa}" % G(sl["E1"])))
            else:
                B.append(res(r"E_1 = β·E'_{tb} = %s × %s = %s \t{ MPa}" % (F(sl["beta"], 3), F(sl["Etb_p"], 2), F(sl["E1"], 2))))
        B.append(h3("b) Mô đun đàn hồi chung trên mặt lớp %s ($E_2$)" % sl["name"]))
        B += reduce_blocks(sl["below"], names_bu[:i + 1], "Et", D, E0, "E_2", "Hình 2")
        B += [h3("c) Ứng suất cắt $τ_{ax}$, $τ_{av}$"),
              eq(r"\f{E_1}{E_2} = \f{%s}{%s} = %s;   \f{H}{D} = %s;   φ = %s°  ⇒  \f{τ_{ax}}{p} = %s"
                 % (F(sl["E1"], 2), F(sl["E2"], 2), F(sl["e1e2"], 3), F(sl["hd"], 3), G(sl["phi"]), F(sl["taup"], 4))),
              eq(r"τ_{ax} = %s × %s = %s \t{ MPa};   τ_{av} = %s \t{ MPa (Hình 6, H = %s cm)}"
                 % (F(sl["taup"], 4), G(pp), F(sl["tax"], 5), F(sl["tav"], 5), G(sl["H"]))),
              h3("d) Lực dính tính toán và kiểm tra"),
              eq(r"C_{tt} = c·K_1·K_2·K_3 = %s × %s × %s × %s = %s \t{ MPa}" % (G(sl["c"]), G(sl["K1"]), G(sl["K2"]), G(sl["K3"]), F(sl["Ctt"], 4))),
              note("$K_3$ = %s: lấy như đất dính, thiên về an toàn." % G(sl["K3"])),
              eq(r"τ_{ax} + τ_{av} = %s + %s = %s \t{ MPa}" % (F(sl["tax"], 5), NEG(sl["tav"], 5), F(sl["lhs"], 5))),
              eq(r"\f{C_{tt}}{K_{cd}^{tr}} = \f{%s}{%s} = %s \t{ MPa}" % (F(sl["Ctt"], 4), F(sl["Kku"], 2), F(sl["rhs"], 4))),
              check(sl["ok"], r"τ_{ax} + τ_{av} = %s \t{ MPa} %s \f{C_{tt}}{K_{cd}^{tr}} = %s \t{ MPa}  ⇒  %s"
                    % (F(sl["lhs"], 5), "≤" if sl["ok"] else ">", F(sl["rhs"], 4), verdict(sl["ok"])))]
        checks.append(dict(key="trl%d" % j, title="Cắt trượt lớp " + sl["name"], lhs=r"τ_{ax} + τ_{av} = %s \t{ MPa}" % F(sl["lhs"], 5),
                           rhs=r"C_{tt}/K_{cd}^{tr} = %s \t{ MPa}" % F(sl["rhs"], 4), ok=sl["ok"], ratio=sl["ratio"], blocks=B,
                           cond=r"τ_{ax} + τ_{av} ≤ C_{tt}/K_{cd}^{tr}", vL=F(sl["lhs"], 5), vR=F(sl["rhs"], 4), unit="MPa"))

    # 3. kéo uốn
    head3 = [h2("3. Kiểm tra cường độ theo tiêu chuẩn chịu kéo uốn trong các lớp vật liệu liền khối"),
             p("Điều kiện (biểu thức 8) và các đại lượng:"),
             eq(r"σ_{ku} ≤ \f{R_{ku}^{tt}}{K_{cd}^{ku}};   σ_{ku} = \o{σ}_{ku}·p·k_b;   R_{ku}^{tt} = K_1·K_2·R_{ku}"),
             p("Mô đun E lấy ở nhiệt độ 10–15°C (cột “E kéo uốn”); $k_b$ = %s. $\\o{σ}_{ku}$ tính theo biểu thức (E.2) "
               "cho lớp tầng mặt và (E.4) cho lớp móng liền khối, Phụ lục E TCCS 38." % G(pj["Kb"]))]
    flex = r["flexural"][::-1]        # trên → dưới
    for j, f in enumerate(flex, start=1):
        B = (head3 if j == 1 else []) + [h3("3.%d. Lớp %s" % (j, f["name"]))]
        i = f["index"]
        if f["below"]:
            B.append(p("Mô đun đàn hồi chung trên mặt các lớp phía dưới ($E_{\\t{ch.m}}$), đổi từ dưới lên:"))
            B += reduce_blocks(f["below"], names_bu[:i], "Eku", D, E0, r"E_{\t{ch.m}}", "Hình 2")
        else:
            B.append(p("Lớp đặt trực tiếp trên nền đất: $E_{\\t{ch.m}} = E_0$ = %s MPa." % G(E0)))
        c = f["ctx"]
        if f["tier"] == "mat":
            top = bu[i:]
            B.append(p("Các lớp từ đáy lớp đang xét lên mặt đường: $h_1$ = %s cm; mô đun trung bình:" % G(c["h1"])))
            if len(top) > 1:
                num = " + ".join("%s × %s" % (G(t["Eku"]), G(t["h"])) for t in top[::-1])
                B.append(eq(r"E_1 = \f{∑E_i·h_i}{∑h_i} = \f{%s}{%s} = %s \t{ MPa}" % (num, G(c["h1"]), F(c["E1"], 2))))
            else:
                B.append(eq(r"E_1 = %s \t{ MPa}" % G(c["E1"])))
            B.append(eq(r"\f{h_1}{D} = \f{%s}{%s} = %s;   \f{E_1}{E_{\t{ch.m}}} = \f{%s}{%s} = %s  ⇒  \o{σ}_{ku} = %s"
                        % (G(c["h1"]), G(D), F(c["hd"], 3), F(c["E1"], 2), F(f["Echm"], 2), F(c["E1_Echm"], 3), F(f["sig_unit"], 3))))
            B.append(note("Tra Hình 7 (tính theo biểu thức E.2)."))
        else:
            top = bu[i + 1:]
            B.append(p("Các lớp phía trên lớp đang xét: tổng bề dày %s cm; mô đun trung bình:" % G(c["ha"])))
            if len(top) > 1:
                num = " + ".join("%s × %s" % (G(t["Eku"]), G(t["h"])) for t in top[::-1])
                B.append(eq(r"E_1 = \f{%s}{%s} = %s \t{ MPa}" % (num, G(c["ha"]), F(c["E1"], 2))))
            else:
                B.append(eq(r"E_1 = %s \t{ MPa}" % G(c["E1"])))
            B.append(eq(r"H = %s + %s = %s \t{ cm};   E_2 = %s \t{ MPa};   E_3 = E_{\t{ch.m}} = %s \t{ MPa}"
                        % (G(c["ha"]), G(c["h1"] - c["ha"]), G(c["h1"]), G(c["E2"]), F(c["E3"], 2))))
            B.append(eq(r"\f{H}{D} = %s;   \f{E_1}{E_2} = %s;   \f{E_2}{E_3} = %s  ⇒  \o{σ}_{ku} = %s"
                        % (F(c["hd"], 3), F(c["E1_E2"], 3), F(c["E2_Echm"], 3), F(f["sig_unit"], 3))))
            B.append(note("Tra Hình 8 (tính theo biểu thức E.4)."))
        B.append(eq(r"σ_{ku} = \o{σ}_{ku}·p·k_b = %s × %s × %s = %s \t{ MPa}" % (F(f["sig_unit"], 3), G(f["p"]), G(f["Kb"]), F(f["sigma"], 3))))
        a, b = K1_FORM.get(f["kind"], ("?", "?"))
        B.append(eq(r"K_1 = \f{%s}{N_e^{%s}} = \f{%s}{\p{%s}^{%s}} = %s;   K_2 = %s" % (a, b, a, SCI(f["Ne_used"]), b, F(f["K1"], 3), F(f["K2"], 1))))
        B.append(eq(r"R_{ku}^{tt} = K_1·K_2·R_{ku} = %s × %s × %s = %s \t{ MPa}" % (F(f["K1"], 3), F(f["K2"], 1), G(f["Rku"]), F(f["Rtt"], 3))))
        B.append(eq(r"\f{R_{ku}^{tt}}{K_{cd}^{ku}} = \f{%s}{%s} = %s \t{ MPa}" % (F(f["Rtt"], 3), F(f["Kku"], 2), F(f["rhs"], 3))))
        B.append(check(f["ok"], r"σ_{ku} = %s \t{ MPa} %s \f{R_{ku}^{tt}}{K_{cd}^{ku}} = %s \t{ MPa}  ⇒  %s"
                       % (F(f["sigma"], 3), "≤" if f["ok"] else ">", F(f["rhs"], 3), verdict(f["ok"]))))
        checks.append(dict(key="ku%d" % j, title="Kéo uốn: " + f["name"], lhs=r"σ_{ku} = %s \t{ MPa}" % F(f["sigma"], 3),
                           rhs=r"R_{ku}^{tt}/K_{cd}^{ku} = %s \t{ MPa}" % F(f["rhs"], 3), ok=f["ok"], ratio=f["ratio"], blocks=B,
                           cond=r"σ_{ku} ≤ R_{ku}^{tt}/K_{cd}^{ku}", vL=F(f["sigma"], 3), vR=F(f["rhs"], 3), unit="MPa"))

    sm = r["surface_min"]
    B = [h2("4. Kiểm tra bề dày tối thiểu tầng mặt (Phụ lục F)"),
         p("Với $N_e = %s$ trục/làn, bề dày tối thiểu tầng mặt cấp cao A1 là %s cm." % (SCI(tr["Ne"]), F(sm["min"], 1))),
         check(sm["ok"], r"h_{\t{mặt}} = %s \t{ cm} %s %s \t{ cm}  ⇒  %s" % (G(sm["h"]), "≥" if sm["ok"] else "<", F(sm["min"], 1), verdict(sm["ok"])))]
    checks.append(dict(key="F", title="Bề dày tầng mặt (Phụ lục F)", lhs=r"h = %s \t{ cm}" % G(sm["h"]),
                       rhs=r"h_{min} = %s \t{ cm}" % F(sm["min"], 1), ok=sm["ok"], ratio=sm["h"] / sm["min"], blocks=B,
                       cond=r"h_{\t{mặt}} ≥ h_{min}", vL=G(sm["h"]), vR=F(sm["min"], 1), unit="cm"))

    # tổng hợp
    rows = []
    for ck in checks:
        rows.append([ck["title"], "$%s$" % ck["cond"], ck["vL"], ck["vR"], ck["unit"],
                     ("+" if ck["ratio"] >= 1 else "−") + F(abs(ck["ratio"] - 1) * 100, 1) + " %", "Đạt" if ck["ok"] else "Không đạt"])
    outro = [h2("5. Tổng hợp kết quả kiểm toán"),
             table(["Tiêu chuẩn kiểm toán", "Điều kiện", "Tính toán", "Cho phép", "Đơn vị", "Dự trữ", "Kết quả"], rows,
                   w=[4.0, 4.0, 1.9, 1.9, 1.3, 2.0, 1.7], size=10),
             concl(r["all_ok"], "KẾT LUẬN: %s %s cường độ theo cả 3 tiêu chuẩn (độ võng đàn hồi, cắt trượt, kéo uốn)."
                   % (alt["name"], "ĐẢM BẢO" if r["all_ok"] else "KHÔNG ĐẢM BẢO"))]
    return dict(name=alt["name"], ok=r["all_ok"], intro=intro, checks=checks, outro=outro)


def compare_blocks(inp, res):
    B = [h1("IV. SO SÁNH CÁC PHƯƠNG ÁN")]
    rows = []
    for alt, r in zip(inp["alternatives"], res):
        d, s = r["deflection"], r["shear"]
        mm = max(r["flexural"], key=lambda f: f["sigma"] / f["rhs"]) if r["flexural"] else None
        H = sum(L["h"] for L in alt["layers"])
        rows.append([alt["name"], G(H), "%s / %s" % (F(d["eq"]["Ech"], 1), F(d["need"], 1)),
                     "%s / %s" % (F(s["lhs"], 4), F(s["rhs"], 4)),
                     ("%s / %s\n(%s)" % (F(mm["sigma"], 3), F(mm["rhs"], 3), mm["name"])) if mm else "–",
                     "Đạt" if r["all_ok"] else "Không đạt"])
    B.append(table(["Phương án", "Tổng bề dày (cm)", "$E_{ch}$ / $K_{cd}·E_{yc}$ (MPa)", "$τ_{ax}+τ_{av}$ / $C_{tt}/K_{cd}$ (MPa)",
                    "$σ_{ku}$ / $R_{ku}^{tt}/K_{cd}$ (MPa), lớp bất lợi nhất", "Kết quả"], rows,
                   w=[2.6, 1.9, 3.0, 3.1, 4.3, 1.8], size=10))
    cmp_ = inp.get("comparison", {})
    n = 1
    if cmp_.get("construction"):
        B += [h2("%d. So sánh biện pháp thi công" % n), p(cmp_["construction"])]
        n += 1
    if cmp_.get("environment"):
        B += [h2("%d. Mỹ quan, môi trường" % n), p(cmp_["environment"])]
        n += 1
    B += [h2("%d. Kết luận" % n), p(cmp_.get("conclusion") or "Căn cứ kết quả kiểm toán, các phương án đều đạt yêu cầu về "
                                   "cường độ; việc lựa chọn dựa vào điều kiện thi công, kinh tế và khả năng duy tu bảo dưỡng.")]
    B.append(h2("Ghi chú về phương pháp tính"))
    for line in [
        "Các bước được tính với độ chính xác đầy đủ, chỉ làm tròn khi trình bày, nên có thể chênh nhẹ so với tính tay làm tròn từng bước.",
        "$E_{ch}$ (Hình 2): lời giải số hệ đàn hồi 2 lớp (Burmister, μ = 0,35) thay cho đọc toán đồ; khi H/D > 2 dùng biểu thức E.1. "
        "Sai khác so với toán đồ khoảng 1–3 %.",
        "$\\o{σ}_{ku}$ (Hình 7, 8): dùng các biểu thức (E.2), (E.4) của Phụ lục E TCCS 38:2022.",
        "$τ_{ax}/p$ (Hình 4, 5): tính số theo hệ 2 lớp (μ₁ = 0,25; μ₂ = 0,35), thiên về an toàn so với toán đồ; "
        "$τ_{av}$ (Hình 6): nội suy tuyến tính theo φ và H.",
    ]:
        B.append(note("– " + line))
    return B


def _html_block(b):
    from .mathmark import html_math, html_text
    b = dict(b)
    if b["k"] in ("eq", "res", "check"):
        b["html"] = html_math(b["s"])
    elif "s" in b:
        b["html"] = html_text(b["s"])
    if b["k"] == "table":
        b["head_html"] = [html_text(x) for x in b["head"]]
        b["rows_html"] = [[html_text(str(x)).replace("\n", "<br>") for x in r] for r in b["rows"]]
    if b["k"] == "fig":
        b = dict(k="fig", layers=[dict(name=L["name"], h=L["h"], Ev=L["Ev"]) for L in b["layers"]], E0=b["E0"])
    return b


def model_html(model):
    """Bản sao của model, mỗi khối có thêm trường html (dùng cho trang web)."""
    hb = lambda B: [_html_block(b) for b in B]
    out = dict(traffic=hb(model["traffic"]), eyc=hb(model["eyc"]), compare=hb(model["compare"]), alts=[])
    for a in model["alts"]:
        out["alts"].append(dict(name=a["name"], ok=a["ok"], intro=hb(a["intro"]), outro=hb(a["outro"]),
                                checks=[dict({k: v for k, v in c.items() if k != "blocks"},
                                             cond_html=_mathmark.html_math(c["cond"]), blocks=hb(c["blocks"]))
                                        for c in a["checks"]]))
    return out


def build_model(inp, tr, eyc, res):
    alts = [alt_blocks(i, alt, r, inp, tr, eyc) for i, (alt, r) in enumerate(zip(inp["alternatives"], res), start=1)]
    return dict(traffic=traffic_blocks(inp, tr), eyc=eyc_blocks(inp, tr, eyc), alts=alts, compare=compare_blocks(inp, res))
