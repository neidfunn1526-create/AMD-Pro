"""Kiểm tra số liệu nhập và cấu tạo kết cấu theo TCCS 38:2022 và lưu ý chấm BTL của thầy (TS. Nguyễn Đức Trọng).

Mỗi lỗi là dict: level, src, msg, alt (chỉ số phương án), layer (chỉ số lớp, đếm từ trên xuống), field.
level: "nhap"  – nhập sai, không tính được (chặn tính toán)
       "loi"   – vi phạm tiêu chuẩn hoặc lưu ý của thầy (nên sửa trước khi nộp)
       "canh_bao" – nên xem lại
"""
import re
import unicodedata

from . import engine as E

THAY = "Lưu ý của thầy"


def unaccent(s):
    s = unicodedata.normalize("NFD", str(s or ""))
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    return s.replace("đ", "d").replace("Đ", "D").lower()


def mat_cat(name):
    """Phân loại vật liệu theo tên lớp."""
    u = unaccent(name)
    if re.search(r"\batb\b|gia co nhua|\bdgcn\b|da dam den|ban rong|\bhhbr\b|tron nhua", u):
        return "atb"
    if re.search(r"\bbtn|be tong nhua", u):
        return "btn"
    if re.search(r"gia co|\bgcxm\b|\bctb\b|be tong ngheo", u):
        if re.search(r"\bdat\b|\bcat\b|a set|a cat|\bvoi\b", u):
            return "dat_gc"
        return "ctb"
    if re.search(r"\bcpdd\b|cap phoi da dam|da dam nuoc|macadam", u):
        return "cpdd"
    if re.search(r"\bcptn\b|cap phoi thien nhien|cap phoi tu nhien|\bcat\b|soi doi|\bdat\b|da lan dat", u):
        return "cptn"
    return "khac"


CAT_TEXT = {"btn": "bê tông nhựa", "atb": "hỗn hợp đá gia cố nhựa (ATB)", "ctb": "đá dăm/CPĐD gia cố xi măng (CTB)",
            "dat_gc": "đất/cát gia cố chất liên kết vô cơ", "cpdd": "cấp phối đá dăm (vật liệu hạt không gia cố)",
            "cptn": "vật liệu kém dính (cấp phối thiên nhiên, cát, đất…)", "khac": "khác"}
BOUND = ("btn", "atb", "ctb", "dat_gc")
ASPHALT = ("btn", "atb")
UNBOUND = ("cpdd", "cptn")

# Phụ lục C TCCS 38 (E võng, E trượt, E kéo uốn, Rku): (lo, hi)
BTN_ROWS = {420: ("BTN chặt, đá dăm ≥ 50%", 300, (1800, 2200), (2.4, 2.8)),
            350: ("BTN chặt, đá dăm ≥ 35%", 250, (1600, 2000), (1.6, 2.0)),
            280: ("BTN chặt, đá dăm ≥ 20%", 200, (1200, 1600), (1.2, 1.6))}
HHBR_ROW = ("Hỗn hợp BTN bán rỗng", 320, 250, (1200, 1600), (1.2, 1.6))
CTB_ROWS = [("Đá dăm gia cố XM, Rn14 ≥ 4 MPa", (600, 800), (0.8, 0.9)),
            ("Đá dăm gia cố XM, Rn14 ≥ 2 MPa", (400, 500), (0.5, 0.6))]
DATGC_ROWS = {"dat": [("Đất tốt nhất gia cố XM/vôi 8–10%", (300, 400), (0.25, 0.35))],
              "aset": [("Á sét gia cố XM/vôi 8–10%", (200, 250), (0.2, 0.25))],
              "cat": [("Cát, á cát gia cố XM, Rn14 < 2 MPa", (180, 180), (0.15, 0.25)),
                      ("Cát, á cát gia cố XM, Rn14 ≥ 2 MPa", (280, 280), (0.4, 0.5)),
                      ("Cát, á cát gia cố XM, Rn14 > 3 MPa", (350, 350), (0.6, 0.7))]}
ATB_RKU = (0.5, 0.8)   # theo lưu ý của thầy
# Bảng 3: BTNC theo cỡ hạt lớn nhất → chiều dày thường dùng (cm)
BTN_USUAL = {19: (6, 8), 16: (5, 7), 12.5: (4, 6), 9.5: (4, 5)}
# Phụ lục F: trị số trong ngoặc (tầng mặt đặt trên lớp hạt gia cố nhựa dày ≥ 10 cm)
F1_ATB = [(9e6, 10), (6e6, 10), (4e6, 7.5), (2e6, 5), (1e6, 5), (0.5e6, 5), (0.1e6, 5), (0, 5)]


def _g(x):
    return ("%g" % x).replace(".", ",")


def _pos(v, rng):
    lo, hi = rng
    return None if hi <= lo else (v - lo) / (hi - lo)


def _num(x):
    if x in (None, ""):
        return None
    return float(str(x).replace(",", "."))


# ------------------------------------------------------------------ 1. nhập liệu (trước khi tính)
FIELD_TEXT = {"h": "chiều dày h", "Ev": "E võng", "Et": "E trượt", "Eku": "E kéo uốn", "Rku": "Rku", "c": "c", "phi": "φ"}
PROJ_TEXT = {"q": "q (%)", "years": "thời hạn thiết kế", "fL": "fL", "D": "D", "p": "p", "Kb": "Kb", "E0": "E0",
             "c": "c nền đất", "phi": "φ nền đất", "P_tt": "tải trọng trục tính toán"}


def prevalidate(inp):
    I = []
    add = lambda msg, **kw: I.append(dict(level="nhap", src="Nhập liệu", msg=msg, **kw))
    pj = inp.get("project", {})
    for k, t in PROJ_TEXT.items():
        v = pj.get(k)
        try:
            x = _num(v)
        except ValueError:
            add("Số liệu chung: ô “%s” = “%s” không phải một số." % (t, v), field=k)
            continue
        if k in ("q", "years", "fL", "D", "p", "Kb", "E0", "P_tt") and (x is None or x <= 0):
            add("Số liệu chung: ô “%s” phải là số dương (đang để “%s”)." % (t, v if v not in (None, "") else "trống"), field=k)
        if k in ("c", "phi") and (x is None or x < 0):
            add("Số liệu chung: ô “%s” chưa nhập hoặc âm." % t, field=k)
    try:
        if _num(pj.get("fL")) and _num(pj["fL"]) > 1:
            add("fL phải ≤ 1 (đang là %s)." % pj["fL"], field="fL")
    except ValueError:
        pass
    veh = [v for v in inp.get("vehicles", []) if v.get("name") or v.get("n")]
    if not veh:
        add("Chưa nhập thành phần xe.")
    for j, v in enumerate(veh):
        for k, t in (("n", "số xe n"), ("Pf", "trục trước"), ("Pr", "trục sau"), ("spacing", "khoảng cách trục")):
            try:
                x = _num(v.get(k))
            except ValueError:
                add("Xe “%s”: ô %s = “%s” không phải một số." % (v.get("name") or j + 1, t, v.get(k)), veh=j, field=k)
                continue
            if k == "n" and (x is None or x < 0):
                add("Xe “%s”: chưa nhập số xe n." % (v.get("name") or j + 1), veh=j, field=k)
    alts = inp.get("alternatives", [])
    if not alts:
        add("Chưa có phương án kết cấu nào.")
    for ai, a in enumerate(alts):
        if not a.get("layers"):
            add("%s chưa có lớp vật liệu." % a.get("name", "Phương án %d" % (ai + 1)), alt=ai)
        for li, L in enumerate(a.get("layers", [])):
            nm = (L.get("name") or "").strip()
            where = "%s, lớp %d%s" % (a.get("name") or "PA%d" % (ai + 1), li + 1, " “%s”" % nm if nm else "")
            if not nm:
                add("%s: chưa đặt tên lớp vật liệu." % where, alt=ai, layer=li, field="name")
            vals = {}
            for k in ("h", "Ev", "Et", "Eku", "Rku", "c", "phi"):
                v = L.get(k)
                try:
                    vals[k] = _num(v)
                except ValueError:
                    rng = "-" in str(v) or "–" in str(v)
                    add("%s: ô %s = “%s” %s" % (where, FIELD_TEXT[k], v,
                        "là một khoảng, hãy chọn 1 trị số cụ thể trong khoảng đó." if rng else "không phải một số."),
                        alt=ai, layer=li, field=k)
            for k in ("h", "Ev", "Et", "Eku"):
                if k in vals and (vals[k] is None or vals[k] <= 0):
                    add("%s: %s phải lớn hơn 0." % (where, FIELD_TEXT[k]), alt=ai, layer=li, field=k)
            if L.get("ku_type", "none") != "none" and "Rku" in vals and not vals["Rku"]:
                add("%s: đã chọn kiểm kéo uốn nhưng chưa nhập Rku." % where, alt=ai, layer=li, field="Rku")
    return I


# ------------------------------------------------------------------ 2. cấu tạo, vật liệu, kết quả
def check_design(inp, tr, res):
    I = []

    def add(level, msg, src=THAY, rule=None, **kw):
        I.append(dict(level=level, src=src, msg=msg, rule=rule, **kw))

    pj = inp["project"]
    if not (40 <= pj["E0"] <= 50):
        add("loi", "E0 = %s MPa nằm ngoài khoảng 40–50 MPa mà hướng dẫn BTL yêu cầu." % _g(pj["E0"]), rule="e0", field="E0")
    cls = E.classify_road([v for v in inp["vehicles"] if v.get("n")], pj.get("terrain") or "dong_bang")
    if pj["road_class"] != cls["cls"] and not (cls["cls"] == "Cấp VI" and pj["road_class"] == "Cấp V"):
        add("loi", "Lưu lượng quy đổi %.0f xcqđ/ngđ ứng với %s (TCVN 4054:2005), nhưng đang chọn %s."
            % (cls["Nqd"], cls["cls"], pj["road_class"]), src="Hướng dẫn BTL", rule="cap", field="road_class")

    alts = inp["alternatives"]
    for ai, (a, r) in enumerate(zip(alts, res)):
        td = a["layers"]
        cats = [mat_cat(L["name"]) for L in td]
        A = a["name"]
        for li, (L, ct) in enumerate(zip(td, cats)):
            _layer_rules(add, A, ai, li, L, ct)
        _structure_rules(add, A, ai, td, cats, tr)
        _result_rules(add, A, ai, td, cats, r)

    # giữa các phương án
    if len(alts) >= 2:
        key = lambda L: L["name"].strip().lower()
        params = {}
        for ai, a in enumerate(alts):
            for li, L in enumerate(a["layers"]):
                params.setdefault(key(L), []).append((ai, li, (L["Ev"], L["Et"], L["Eku"], L["Rku"]), L["name"]))
        for lst in params.values():
            if len({p for _, _, p, _ in lst}) > 1:
                add("loi", "Vật liệu “%s” có ở nhiều phương án nhưng thông số (E võng, E trượt, E kéo uốn, Rku) khác nhau. "
                    "Cùng một vật liệu thì thông số phải giống nhau." % lst[0][3], src="Hướng dẫn BTL", rule="cung_ts",
                    alt=lst[1][0], layer=lst[1][1])
        sets = [{(mat_cat(L["name"]), key(L)) for L in a["layers"]} for a in alts]
        for i in range(len(alts)):
            for j in range(i + 1, len(alts)):
                if sets[i] == sets[j]:
                    add("loi", "%s và %s dùng cùng các loại vật liệu, chỉ khác chiều dày: chỉ được tính là 1 phương án. "
                        "Hãy thay ít nhất 1 loại vật liệu." % (alts[i]["name"], alts[j]["name"]), rule="khac_pa", alt=j)
    order = {"nhap": 0, "loi": 1, "canh_bao": 2}
    I.sort(key=lambda x: order[x["level"]])
    return I


def _layer_rules(add, A, ai, li, L, ct):
    w = "%s – lớp “%s”" % (A, L["name"])
    kw = dict(alt=ai, layer=li)
    ku = L.get("ku_type", "none")
    # kéo uốn bắt buộc / không áp dụng
    need = {"btn": ("btn1", "btn2"), "atb": ("btn1", "btn2"), "ctb": ("da_vc",), "dat_gc": ("dat_vc",)}
    if ct in need and ku not in need[ct]:
        sug = {"btn": "“BTN chặt loại I…” (hoặc loại II)", "atb": "“BTN loại II, BTN rỗng, hỗn hợp nhựa khác”",
               "ctb": "“Đá, sỏi cuội gia cố chất liên kết vô cơ”", "dat_gc": "“Đất gia cố chất liên kết vô cơ”"}[ct]
        add("loi", "%s: %s phải kiểm toán kéo uốn. Ở cột “Kiểm kéo uốn / loại vật liệu” hãy chọn %s."
            % (w, CAT_TEXT[ct].capitalize(), sug), rule="ku", field="ku_type", **kw)
    if ct in UNBOUND and ku != "none":
        add("loi", "%s: vật liệu hạt không gia cố không chịu kéo uốn; chọn “Không kiểm kéo uốn”." % w, src="TCCS 38 điều 3.7",
            rule="ku", field="ku_type", **kw)
    # tầng
    if ct == "btn" and L.get("tier") != "mat":
        add("canh_bao", "%s: lớp BTN nên thuộc tầng mặt." % w, src="TCCS 38", rule="day", field="tier", **kw)
    if ct in ("atb", "ctb", "dat_gc", "cpdd", "cptn") and L.get("tier") == "mat":
        add("canh_bao", "%s: %s là vật liệu tầng móng, đang đặt ở tầng mặt." % (w, CAT_TEXT[ct]), src="TCCS 38 điều 5.3",
            rule="day", field="tier", **kw)
    # kiểm trượt lớp kém dính
    if ct == "cptn" and not (L.get("c") and L.get("phi")):
        add("loi", "%s: vật liệu kém dính phải kiểm toán cắt trượt trong lớp. Nhập c (MPa) và φ (°) của lớp "
            "(cấp phối thiên nhiên tham khảo Bảng C.2: c = 0,02–0,05 MPa, φ = 40°)." % w, rule="trl", field="c", **kw)
    # bảng mô đun của thầy (ưu tiên), không có thì theo Phụ lục C
    Ev, Et, Eku, R = L["Ev"], L["Et"], L["Eku"], L["Rku"]
    T = teacher_row(L["name"])
    if T:
        _teacher_rules(add, w, L, T, kw)
    src = "Phụ lục C TCCS 38"
    if ct == "btn":
        row = BTN_ROWS.get(int(round(Ev)))
        if T:
            pass
        elif not row:
            add("loi", "%s: E võng = %s MPa không đúng Bảng C.1 (BTN chặt: 420 / 350 / 280 MPa ứng với đá dăm ≥ 50 / 35 / 20 %%)."
                % (w, _g(Ev)), src=src, rule="vl", field="Ev", **kw)
        else:
            nm, et, ek, rr = row
            if abs(Et - et) > 0.5:
                add("loi", "%s: %s có E trượt = %s MPa theo Bảng C.1 (đang nhập %s)." % (w, nm, et, _g(Et)), src=src, rule="vl", field="Et", **kw)
            if not ek[0] <= Eku <= ek[1]:
                add("loi", "%s: E kéo uốn phải trong %s–%s MPa (%s, Bảng C.1), đang nhập %s." % (w, ek[0], ek[1], nm, _g(Eku)),
                    src=src, rule="vl", field="Eku", **kw)
            if not rr[0] <= R <= rr[1]:
                add("loi", "%s: Rku phải trong %s–%s MPa (%s, Bảng C.1), đang nhập %s." % (w, _g(rr[0]), _g(rr[1]), nm, _g(R)),
                    src=src, rule="vl", field="Rku", **kw)
        _btn_thickness(add, w, L, kw)
    elif ct == "atb" and not T:
        u = unaccent(L["name"])
        if re.search(r"ban rong|hhbr", u):
            nm, ev, et, ek, rr = HHBR_ROW
            if not rr[0] <= R <= rr[1]:
                add("loi", "%s: Rku của %s lấy %s–%s MPa (Bảng C.1), đang nhập %s." % (w, nm, _g(rr[0]), _g(rr[1]), _g(R)),
                    src=src, rule="vl", field="Rku", **kw)
        elif not ATB_RKU[0] <= R <= ATB_RKU[1]:
            add("loi", "%s: CPĐD gia cố nhựa lấy Rku = 0,5–0,8 MPa, đang nhập %s." % (w, _g(R)), rule="vl", field="Rku", **kw)
    elif ct == "ctb":
        if not T:
            _range_rules(add, w, L, CTB_ROWS, src, kw)
        if L["h"] < 14:
            add("loi", "%s: móng đá dăm gia cố xi măng dày %s cm, nhỏ hơn chiều dày thường dùng 14–18 cm (Bảng 3)."
                % (w, _g(L["h"])), rule="ctb", field="h", **kw)
        elif L["h"] > 18:
            add("canh_bao", "%s: dày %s cm > 18 cm (chiều dày đầm nén hiệu quả, điều 5.8.3): phải chia 2 lớp thi công."
                % (w, _g(L["h"])), src="TCCS 38 điều 5.8.3", rule="ctb", field="h", **kw)
    elif ct == "dat_gc":
        u = unaccent(L["name"])
        grp = "aset" if "a set" in u else ("cat" if re.search(r"\bcat\b|a cat", u) else "dat")
        _range_rules(add, w, L, DATGC_ROWS[grp], src, kw)
    elif ct in UNBOUND and not T:
        u = unaccent(L["name"])
        if ct == "cptn" and re.search(r"cap phoi thien nhien|cap phoi tu nhien|\bcptn\b", u):
            rng, nm = (150, 200), "Cấp phối thiên nhiên"
        elif re.search(r"loai (ii|2)\b", u):
            rng, nm = (200, 250), "CPĐD loại II"
        elif re.search(r"loai (i|1)\b|da dam nuoc", u):
            rng, nm = (250, 300), "CPĐD loại I / đá dăm nước"
        else:
            rng = None
        if rng:
            for k in ("Ev", "Et", "Eku"):
                if not rng[0] <= L[k] <= rng[1]:
                    add("loi", "%s: %s lấy E = %s–%s MPa (Bảng C.2), đang nhập %s = %s." % (w, nm, rng[0], rng[1],
                        FIELD_TEXT[k], _g(L[k])), src=src, rule="vl", field=k, **kw)
                    break
    if ct in ("ctb", "dat_gc", "cpdd", "cptn") and not T and not (Ev == Et == Eku):
        add("canh_bao", "%s: Bảng C.2 cho cùng một trị số E cho cả 3 trường hợp tính (võng, trượt, kéo uốn); "
            "đang nhập %s / %s / %s." % (w, _g(Ev), _g(Et), _g(Eku)), src=src, rule="vl", field="Et", **kw)


_RANGES = None


def ranges():
    global _RANGES
    if _RANGES is None:
        import json
        import os
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "ranges.json"), encoding="utf-8") as f:
            _RANGES = json.load(f)["items"]
    return _RANGES


def teacher_row(name):
    u = unaccent(name)
    return next((r for r in ranges() if re.search(r["match"], u)), None)


def _rng_txt(r):
    return ("%s–%s" % (_g(r[0]), _g(r[1]))) if r[0] != r[1] else _g(r[0])


def _teacher_rules(add, w, L, T, kw):
    src = "Bảng mô đun của thầy"
    lab = T["label"]
    Ev = L["Ev"]
    if not T["Ev"][0] <= Ev <= T["Ev"][1]:
        add("loi", "%s: %s lấy E võng (30°C) = %s MPa theo bảng của thầy, đang nhập %s." % (w, lab, _rng_txt(T["Ev"]), _g(Ev)),
            src=src, rule="vl", field="Ev", **kw)
    for k, txt in (("Et", "E trượt (60°C)"), ("Eku", "E kéo uốn (10–15°C)")):
        spec = T[k]
        if spec == "same":
            if abs(L[k] - Ev) > 1e-6:
                add("loi", "%s: theo bảng của thầy, %s của %s lấy giống E võng (= %s MPa), đang nhập %s."
                    % (w, txt, lab, _g(Ev), _g(L[k])), src=src, rule="vl", field=k, **kw)
        elif spec and not spec[0] <= L[k] <= spec[1]:
            add("loi", "%s: %s lấy %s = %s MPa theo bảng của thầy, đang nhập %s." % (w, lab, txt, _rng_txt(spec), _g(L[k])),
                src=src, rule="vl", field=k, **kw)
    R = L["Rku"]
    if T.get("Rku") and L.get("ku_type", "none") != "none":
        if not T["Rku"][0] <= R <= T["Rku"][1]:
            add("loi", "%s: Rku của %s lấy %s MPa (%s), đang nhập %s." % (w, lab, _rng_txt(T["Rku"]),
                (T.get("note") or {}).get("Rku", ""), _g(R)), src=src, rule="vl", field="Rku", **kw)
        elif T.get("rku_link"):
            (e1, r1), (e2, r2) = T["rku_link"]
            exp = r1 + (r2 - r1) * (min(max(Ev, e1), e2) - e1) / (e2 - e1)
            if abs(R - exp) > 0.1 + 1e-9:
                add("loi", "%s: E = %s MPa thì Rku nên khoảng %s MPa (đang %s). Tránh lấy E %s mà Rku %s – vật liệu cường độ "
                    "cao thì cả E và Rku cùng lớn." % (w, _g(Ev), ("%.2f" % exp).replace(".", ","), _g(R),
                    "cao" if R < exp else "thấp", "thấp" if R < exp else "cao"), src=THAY, rule="vl", field="Rku", **kw)


def _range_rules(add, w, L, rows, src, kw):
    Ev, R = L["Ev"], L["Rku"]
    row = next((r for r in rows if r[1][0] - 1e-9 <= Ev <= r[1][1] + 1e-9), None)
    if not row:
        txt = "; ".join("%s: %s–%s MPa" % (r[0], r[1][0], r[1][1]) if r[1][0] != r[1][1] else "%s: %s MPa" % (r[0], r[1][0])
                        for r in rows)
        add("loi", "%s: E = %s MPa không thuộc khoảng của Bảng C.2 (%s)." % (w, _g(Ev), txt), src=src, rule="vl", field="Ev", **kw)
        return
    nm, er, rr = row
    if not rr[0] - 1e-9 <= R <= rr[1] + 1e-9:
        add("loi", "%s: với E = %s MPa (%s), Rku phải lấy %s–%s MPa; đang nhập %s." % (w, _g(Ev), nm, _g(rr[0]), _g(rr[1]), _g(R)),
            src=src, rule="vl", field="Rku", **kw)
        return
    pe, pr = _pos(Ev, er), _pos(R, rr)
    if pe is not None and pr is not None and abs(pe - pr) > 0.5:
        add("loi", "%s: E lấy %s nhưng Rku lại lấy %s trong khoảng (%s: E %s–%s, Rku %s–%s MPa). "
            "Vật liệu cường độ cao thì cả E và Rku cùng lấy trị số lớn, và ngược lại."
            % (w, "cận trên" if pe > pr else "cận dưới", "cận dưới" if pe > pr else "cận trên", nm, er[0], er[1],
               _g(rr[0]), _g(rr[1])), rule="vl", field="Rku", **kw)


def _btn_thickness(add, w, L, kw):
    m = re.search(r"(\d+(?:[.,]\d+)?)", L["name"])
    dmax = float(m.group(1).replace(",", ".")) if m else None
    if dmax and dmax in BTN_USUAL:
        if L["h"] < 2 * dmax / 10:
            add("loi", "%s: dày %s cm < 2 lần cỡ hạt lớn nhất (%s cm), Bảng 3." % (w, _g(L["h"]), _g(2 * dmax / 10)),
                src="TCCS 38 Bảng 3", rule="day", field="h", **kw)
        lo, hi = BTN_USUAL[dmax]
        if not lo <= L["h"] <= hi and L["h"] <= 8:
            add("canh_bao", "%s: chiều dày thường dùng của BTNC %s là %s–%s cm (Bảng 3), đang là %s cm."
                % (w, _g(dmax), lo, hi, _g(L["h"])), src="TCCS 38 Bảng 3", rule="day", field="h", **kw)
    if L["h"] > 8:
        add("loi", "%s: dày %s cm > 8 cm, quá chiều dày đầm nén hiệu quả của BTN chặt (điều 5.8.3): phải tách thành 2 lớp."
            % (w, _g(L["h"])), src="TCCS 38 điều 5.8.3", rule="day", field="h", **kw)


def _structure_rules(add, A, ai, td, cats, tr):
    n = len(td)
    # thứ tự tầng
    seen_mong = False
    for li, L in enumerate(td):
        if L.get("tier") == "mong":
            seen_mong = True
        elif seen_mong:
            add("loi", "%s: lớp “%s” thuộc tầng mặt nhưng nằm dưới lớp tầng móng." % (A, L["name"]), src="Cấu tạo", rule="day",
                alt=ai, layer=li, field="tier")
    # kết cấu ngược
    for li in range(n):
        ct = cats[li]
        if ct == "dat_gc" and li > 0 and cats[li - 1] in ASPHALT:
            add("loi", "%s: “%s” (đất gia cố) đặt ngay dưới lớp nhựa: rủi ro nứt phản ánh rất cao, thực tế không ai làm. "
                "Lớp móng trên dưới BTN nên là CPĐD, CTB hoặc ATB." % (A, td[li]["name"]), rule="nguoc", alt=ai, layer=li)
        if ct == "dat_gc":
            stronger = [j for j in range(li + 1, n) if cats[j] in ("cpdd", "ctb")]
            if stronger:
                j = stronger[0]
                add("loi", "%s: kết cấu ngược – “%s” đặt dưới lớp đất gia cố “%s”. Vật liệu tốt hơn (CPĐD, CTB) phải ở trên, "
                    "đất gia cố chỉ nên làm móng dưới." % (A, td[j]["name"], td[li]["name"]), rule="nguoc", alt=ai, layer=j)
        if ct in UNBOUND:
            below_ctb = [j for j in range(li + 1, n) if cats[j] == "ctb"]
            if below_ctb:
                j = below_ctb[0]
                add("canh_bao", "%s: vật liệu hạt không gia cố “%s” đặt trên lớp đá gia cố xi măng “%s” (kết cấu ngược). "
                    "Thông thường CTB làm móng trên, CPĐD làm móng dưới." % (A, td[li]["name"], td[j]["name"]),
                    src="Cấu tạo", rule="nguoc", alt=ai, layer=li)
    for li in range(n - 1):
        up, dn = td[li], td[li + 1]
        if up.get("tier") == "mong" and dn.get("tier") == "mong" and dn["Ev"] > up["Ev"] and cats[li + 1] in UNBOUND \
                and cats[li] in UNBOUND:
            add("canh_bao", "%s: mô đun tăng theo chiều sâu (“%s” E = %s nằm trên “%s” E = %s). Thường lớp dưới yếu hơn lớp trên."
                % (A, up["name"], _g(up["Ev"]), dn["name"], _g(dn["Ev"])), src="Cấu tạo", rule="nguoc", alt=ai, layer=li + 1)
    h_asph = 0.0
    btn_sum = sum(L["h"] for L, c in zip(td, cats) if c == "btn")
    atb_idx = [i for i, c in enumerate(cats) if c == "atb"]
    # có ATB: giảm BTN về tối thiểu
    if atb_idx:
        i = atb_idx[0]
        hmin = next(v for lim, v in F1_ATB if tr["Ne"] >= lim)
        hmin_full = next(v for lim, v in E.F1 if tr["Ne"] >= lim)
        if td[i]["h"] < 10:
            add("canh_bao", "%s: lớp “%s” dày %s cm < 10 cm nên chưa được giảm bề dày tầng mặt theo Phụ lục F."
                % (A, td[i]["name"], _g(td[i]["h"])), src="TCCS 38 Phụ lục F", rule="atb", alt=ai, layer=i, field="h")
        elif btn_sum > max(hmin, 7) + 1e-6:
            add("loi", "%s: đã dùng lớp “%s” thì phải giảm BTN đến mức tối thiểu để giảm chi phí. Tổng BTN đang %s cm; "
                "tối thiểu theo Phụ lục F khi đặt trên lớp gia cố nhựa ≥ 10 cm là %s cm (bình thường %s cm), "
                "thường dùng 1 lớp BTNC dày 5–7 cm. Nếu kiểm toán không đạt thì tăng chiều dày lớp móng dưới."
                % (A, td[i]["name"], _g(btn_sum), _g(hmin), _g(hmin_full)), rule="atb", alt=ai, layer=0, field="h")
    # có CTB: tổng lớp nhựa ≥ chiều dày lớp gia cố và ≥ 14 cm
    for li, ct in enumerate(cats):
        if ct in ASPHALT:
            h_asph += td[li]["h"]
        if ct == "ctb":
            hc = td[li]["h"]
            if h_asph < hc - 1e-6 or h_asph < 14 - 1e-6:
                add("loi", "%s: tổng chiều dày các lớp dùng nhựa phía trên (BTN + CPĐD gia cố nhựa) = %s cm phải ≥ chiều dày "
                    "lớp “%s” (%s cm) và tối thiểu 14–18 cm để hạn chế nứt phản ánh (TCCS 38 điều 5.2.5)."
                    % (A, _g(h_asph), td[li]["name"], _g(hc)), rule="ctb", alt=ai, layer=li, field="h")
            break


def _result_rules(add, A, ai, td, cats, r):
    d = r["deflection"]
    ex = d["ratio"] - 1
    if ex > 0.03:
        # gợi ý lớp móng dưới cùng không gia cố
        lo = next((L["name"] for L, c in zip(td[::-1], cats[::-1]) if c in UNBOUND), td[-1]["name"])
        add("loi", "%s: Ech = %s MPa lớn hơn Kdv·Eyc = %s MPa tới %s %% (thầy khống chế không quá 3 %%). "
            "Giảm chiều dày lớp móng dưới (ví dụ “%s”) cho sát yêu cầu." % (A, ("%.2f" % d["eq"]["Ech"]).replace(".", ","),
            ("%.2f" % d["need"]).replace(".", ","), ("%.1f" % (ex * 100)).replace(".", ","), lo), rule="ech3", alt=ai)
    fails = []
    if not d["ok"]:
        fails.append("độ võng")
    if not r["shear"]["ok"]:
        fails.append("cắt trượt nền đất")
    fails += ["cắt trượt lớp " + s["name"] for s in r.get("shear_layers", []) if not s["ok"]]
    fails += ["kéo uốn lớp " + f["name"] for f in r["flexural"] if not f["ok"]]
    if not r["surface_min"]["ok"]:
        fails.append("bề dày tối thiểu tầng mặt")
    if fails:
        add("loi", "%s chưa đạt: %s." % (A, ", ".join(fails)), src="Kết quả kiểm toán", rule="kq", alt=ai)


# ------------------------------------------------------------------ 3. bảng đối chiếu theo lưu ý
NOTES = [
    ("ech3", "Ech không vượt Kdv·Eyc quá 3 %", THAY),
    ("ku", "Kiểm toán kéo uốn cho mọi lớp BTN, ATB, CPĐD gia cố XM, đất gia cố", THAY),
    ("beta", "E3 khi kiểm kéo uốn: chỉ 1 lớp + nền thì không nhân β", THAY),
    ("trl", "Kiểm toán cắt trượt lớp cấp phối thiên nhiên / vật liệu kém dính", THAY),
    ("nguoc", "Không chọn kết cấu ngược (CPĐD dưới đất gia cố, đất gia cố ngay dưới BTN)", THAY),
    ("vl", "E võng, E trượt, E kéo uốn, Rku theo bảng mô đun của thầy (không có thì Phụ lục C), E và Rku đồng bộ", THAY),
    ("atb", "Có lớp ATB (CPĐD gia cố nhựa) thì giảm BTN đến mức tối thiểu", THAY),
    ("ctb", "Có CTB: dày 14–18 cm, tổng lớp nhựa ≥ chiều dày CTB và ≥ 14 cm", THAY),
    ("day", "Chiều dày từng lớp và thứ tự tầng theo Bảng 3 TCCS 38", "TCCS 38"),
    ("khac_pa", "2 phương án khác nhau ít nhất 1 loại vật liệu", THAY),
    ("cung_ts", "Cùng vật liệu ở 2 phương án thì cùng thông số", "Hướng dẫn BTL"),
    ("kq", "Đạt cả 3 tiêu chuẩn kiểm toán cường độ", "TCCS 38"),
]


def checklist(inp, res, issues):
    """Mỗi phương án: list {key, title, src, status: dat|chua|xem|na, msgs}."""
    out = []
    for ai, (a, r) in enumerate(zip(inp["alternatives"], res)):
        cats = [mat_cat(L["name"]) for L in a["layers"]]
        appl = {"atb": "atb" in cats, "ctb": "ctb" in cats,
                "trl": "cptn" in cats or bool(r.get("shear_layers")),
                "beta": any(f["below"] and f["below"].get("single") for f in r["flexural"]),
                "ku": any(c in BOUND for c in cats), "khac_pa": len(inp["alternatives"]) > 1,
                "cung_ts": len(inp["alternatives"]) > 1}
        rows = []
        for key, title, src in NOTES:
            mine = [x for x in issues if x.get("rule") == key and x.get("alt") == ai]
            if key in ("khac_pa", "cung_ts"):
                mine = [x for x in issues if x.get("rule") == key]
            if key == "trl":
                mine += [dict(level="loi", msg="Cắt trượt lớp “%s” không đạt." % s["name"]) for s in r.get("shear_layers", [])
                         if not s["ok"]]
            if not appl.get(key, True) and not mine:
                st, note = "na", "Không áp dụng (phương án không có lớp này)."
            elif any(x["level"] in ("nhap", "loi") for x in mine):
                st, note = "chua", ""
            elif mine:
                st, note = "xem", ""
            else:
                st, note = "dat", {
                    "ech3": "Ech dư %s %% so với Kdv·Eyc." % ("%.1f" % ((r["deflection"]["ratio"] - 1) * 100)).replace(".", ","),
                    "beta": "Phần mềm đã tính E3 không nhân β cho các trường hợp này.",
                    "trl": "Đã kiểm toán: " + ", ".join(s["name"] for s in r.get("shear_layers", [])) + ".",
                }.get(key, "")
            if key == "ech3" and st == "dat" and r["deflection"]["ratio"] < 1:
                st, note = "chua", "Ech chưa đạt yêu cầu."
            rows.append(dict(key=key, title=title, src=src, status=st, note=note, msgs=[x["msg"] for x in mine]))
        out.append(rows)
    common = []
    for key, title in (("e0", "E0 trong khoảng 40–50 MPa"), ("cap", "Cấp đường đúng theo lưu lượng xe con quy đổi")):
        mine = [x for x in issues if x.get("rule") == key]
        common.append(dict(key=key, title=title, src="Hướng dẫn BTL", status="chua" if mine else "dat", note="",
                           msgs=[x["msg"] for x in mine]))
    return dict(alts=out, common=common)
