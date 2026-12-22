"""Bộ tính áo đường mềm theo TCCS 38:2022/TCĐBVN.
Mọi bước tính giữ nguyên độ chính xác số học; chỉ làm tròn khi hiển thị.
"""
import math

# ---------------------------------------------------------------- bảng tra
K_DV = {0.98: 1.29, 0.95: 1.17, 0.90: 1.10, 0.85: 1.06, 0.80: 1.02}   # Bảng 8, độ võng
K_KU = {0.98: 1.10, 0.95: 1.00, 0.90: 0.94, 0.85: 0.90, 0.80: 0.87}   # Bảng 8, kéo uốn + cắt trượt

# Bảng 9 - Eyc (MPa) theo Ntt (trục/làn.ngày đêm); tải trục tiêu chuẩn 100 kN và 120 kN
EYC = {
    100: {
        "A1": {50: 133, 100: 147, 200: 160, 500: 178, 1000: 192, 2000: 207, 5000: 224, 7000: 235},
        "A2": {20: 91, 50: 110, 100: 122, 200: 135, 500: 153},
        "B1": {20: 64, 50: 82, 100: 94},
    },
    120: {
        "A1": {20: 127, 50: 146, 100: 161, 200: 173, 500: 190, 1000: 204, 2000: 218, 5000: 235, 7000: 253},
        "A2": {10: 90, 20: 103, 50: 120, 100: 133, 200: 146, 500: 163},
        "B1": {20: 79, 50: 98, 100: 111},
    },
}
# Bảng 10 - Eyc tối thiểu (MPa): cấp đường -> loại tầng mặt
EYC_MIN = {
    "Cao tốc / Cấp I": {"A1": 180},
    "Cấp II": {"A1": 160},
    "Cấp III": {"A1": 140, "A2": 120},
    "Cấp IV": {"A1": 130, "A2": 100, "B1": 75},
    "Cấp V": {"A2": 80},
}
BETA_T = [(0.50, 1.033), (0.75, 1.069), (1.00, 1.107), (1.25, 1.136), (1.50, 1.178), (1.75, 1.198), (2.00, 1.210)]
K2_SHEAR = [(100, 1.0), (1000, 0.8), (5000, 0.65), (1e18, 0.6)]   # Bảng 12
K3_SOIL = {"Đất dính (sét, á sét, á cát...)": 1.5, "Cát nhỏ": 3.0, "Cát trung": 6.0, "Cát thô": 7.0}
# Hình 6 - tau_av (MPa) tại H = 100 cm theo phi (độ) -> tuyến tính theo H qua gốc toạ độ
TAV_100 = [(5, 0.0035), (10, 0.0020), (13, 0.00115), (20, -0.0010), (30, -0.0040), (40, -0.0070)]
# Phụ lục F - bề dày tối thiểu tầng mặt cấp cao A1 (cm) theo Ne tích luỹ 15 năm
F1 = [(9e6, 20), (6e6, 15), (4e6, 12.5), (2e6, 10), (1e6, 9), (0.5e6, 8), (0.1e6, 7), (0, 6)]

# TCVN 4054:2005 — hệ số quy đổi ra xe con (Bảng 2), cấp đường theo lưu lượng xcqđ/ngđ (Bảng 3),
# tốc độ thiết kế (Bảng 4) và số làn xe tối thiểu (Bảng 6).
TERRAINS = {"dong_bang": "Đồng bằng và đồi", "nui": "Miền núi"}
PCU = {"dong_bang": {"xe_con": 1.0, "tai_2truc": 2.0, "tai_3truc": 2.5, "keo_mooc": 4.0},
       "nui": {"xe_con": 1.0, "tai_2truc": 2.5, "tai_3truc": 3.0, "keo_mooc": 5.0}}
PCU_KIND = {"xe_con": "Xe con", "tai_2truc": "Xe tải 2 trục, xe buýt < 25 chỗ",
            "tai_3truc": "Xe tải ≥ 3 trục, xe buýt lớn", "keo_mooc": "Xe kéo moóc"}
CLASS_BY_N = [(15000, "Cao tốc / Cấp I"), (6000, "Cấp II"), (3000, "Cấp III"), (500, "Cấp IV"), (200, "Cấp V"), (0, "Cấp VI")]
SPEED = {"Cao tốc / Cấp I": (120, None), "Cấp II": (100, None), "Cấp III": (80, 60), "Cấp IV": (60, 40),
         "Cấp V": (40, 30), "Cấp VI": (30, 20)}
LANES = {"Cao tốc / Cấp I": 6, "Cấp II": 4, "Cấp III": 2, "Cấp IV": 2, "Cấp V": 1, "Cấp VI": 1}
FL_BY_LANES = {1: 1.0, 2: 0.55, 3: 0.55, 4: 0.35, 6: 0.30}
SURFACE_BY_CLASS = {"Cao tốc / Cấp I": "A1", "Cấp II": "A1", "Cấp III": "A1", "Cấp IV": "A1", "Cấp V": "A2", "Cấp VI": "A2"}


def pcu_kind(v):
    if not v.get("Pr"):
        return "xe_con"
    axles = 1 + int(v.get("n_rear") or 1)
    return "tai_2truc" if axles <= 2 else "tai_3truc"


def classify_road(vehicles, terrain="dong_bang"):
    """Quy đổi lưu lượng ra xe con và đề xuất cấp đường (TCVN 4054:2005)."""
    terrain = terrain if terrain in PCU else "dong_bang"
    rows, Nqd = [], 0.0
    for v in vehicles:
        if not v.get("n"):
            continue
        kind = pcu_kind(v)
        a = PCU[terrain][kind]
        rows.append(dict(name=v["name"], n=v["n"], kind=kind, kind_text=PCU_KIND[kind], a=a, nqd=a * v["n"]))
        Nqd += a * v["n"]
    lim, cls = next((lim, c) for lim, c in CLASS_BY_N if Nqd > lim or lim == 0)
    vd, vn = SPEED[cls]
    V = vd if terrain == "dong_bang" or vn is None else vn
    lanes = LANES[cls]
    fL = FL_BY_LANES.get(lanes, 0.55)
    surface = SURFACE_BY_CLASS[cls]
    emin = EYC_MIN.get(cls if cls != "Cấp VI" else "Cấp V", {}).get(surface)
    fL_text = {1: "Đường có 1 làn xe nên", 2: "Đường có 2 làn xe, không có dải phân cách giữa nên",
               4: "Đường có 4 làn xe và có dải phân cách giữa nên", 6: "Đường có 6 làn xe trở lên nên"}.get(lanes, "")
    return dict(rows=rows, Nqd=Nqd, terrain=terrain, terrain_text=TERRAINS[terrain], cls=cls, lim=lim, V=V,
                lanes=lanes, fL=fL, fL_text=fL_text, surface=surface, emin=emin)


WHEEL_C2 = {"Cụm bánh đôi": 1.0, "Bánh đơn": 6.4, "Cụm 4 bánh": 0.38}
KU_TYPES = {
    "none":  "Không kiểm kéo uốn",
    "btn1":  "BTN chặt loại I / polime (k2 = 1,0; thời hạn 15 năm)",
    "btn2":  "BTN loại II, BTN rỗng, hỗn hợp nhựa khác (k2 = 0,8; thời hạn 10 năm)",
    "da_vc": "Đá, sỏi cuội gia cố chất liên kết vô cơ",
    "dat_vc": "Đất gia cố chất liên kết vô cơ",
}


def interp(x, table):
    xs = [a for a, _ in table]
    ys = [b for _, b in table]
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    for i in range(len(xs) - 1):
        if xs[i] <= x <= xs[i + 1]:
            return ys[i] + (ys[i + 1] - ys[i]) * (x - xs[i]) / (xs[i + 1] - xs[i])


def beta(hd):
    """Hệ số điều chỉnh β theo Bảng 11; H/D>2 dùng β=1,114.(H/D)^0,12 (biểu thức 6)."""
    if hd > 2.0:
        return 1.114 * hd ** 0.12
    if hd < 0.5:
        # ngoài khoảng bảng: ngoại suy tuyến tính theo 2 điểm đầu, không nhỏ hơn 1
        b = BETA_T[0][1] - (BETA_T[1][1] - BETA_T[0][1]) / 0.25 * (0.5 - hd)
        return max(1.0, b)
    return interp(hd, BETA_T)


# --------------------------------------------------------------- giao thông
def traffic(vehicles, P_tt=100.0, q=0.06, years=15, fL=0.35, min_axle=25.0):
    """vehicles: list dict {name, Pf, Pr, n_rear, wheel, spacing, n}. Trả về dict kết quả."""
    rows = []
    Ntk = 0.0
    for v in vehicles:
        n = float(v["n"])
        Pf, Pr = v.get("Pf"), v.get("Pr")
        nr = int(v.get("n_rear") or 1)
        wheel = v.get("wheel") or "Cụm bánh đôi"
        sp = float(v.get("spacing") or 0)
        for kind, P in (("Trục trước", Pf), ("Trục sau", Pr)):
            if P in (None, "", 0):
                continue
            P = float(P)
            if kind == "Trục trước":
                m, c2, count = 1, 6.4, n
            else:
                c2 = WHEEL_C2.get(wheel, 1.0)
                if nr > 1 and sp >= 3.0:        # khoảng cách ≥3 m: coi là các trục riêng rẽ
                    m, count = 1, n * nr
                else:
                    m, count = nr, n
            c1 = 1 + 1.2 * (m - 1)
            ignored = P < min_axle
            N = 0.0 if ignored else c1 * c2 * count * (P / P_tt) ** 4.4
            Ntk += N
            rows.append(dict(vehicle=v["name"], axle=kind, P=P, C1=c1, C2=c2, n=count, N=N,
                             ignored=ignored, m=m))
    Ntt = Ntk * fL
    fac = ((1 + q) ** years - 1) / (q * (1 + q) ** (years - 1)) if q > 0 else years
    Ne = fac * 365 * Ntt
    return dict(rows=rows, Ntk=Ntk, Ntt=Ntt, fL=fL, q=q, years=years, factor=fac, Ne=Ne, P_tt=P_tt)


def ne_years(Ntt, q, years):
    fac = ((1 + q) ** years - 1) / (q * (1 + q) ** (years - 1)) if q > 0 else years
    return fac * 365 * Ntt


# --------------------------------------------------------------------- Eyc
def eyc_required(Ntt, surface="A1", load=100, road_class="Cấp II", override_min=None):
    tab = EYC[load][surface]
    xs = sorted(tab)
    pts = [(x, tab[x]) for x in xs]
    note = ""
    if Ntt < xs[0]:
        val = tab[xs[0]]
        note = f"Ntt < {xs[0]}: lấy theo giá trị nhỏ nhất của bảng"
        lo = hi = None
    elif Ntt > xs[-1]:
        val = tab[xs[-1]]
        note = f"Ntt > {xs[-1]}: lấy theo giá trị lớn nhất của bảng"
        lo = hi = None
    else:
        val = interp(Ntt, pts)
        lo = max(x for x in xs if x <= Ntt)
        hi = min(x for x in xs if x >= Ntt)
    emin = override_min if override_min else EYC_MIN.get(road_class, {}).get(surface)
    eyc = max(val, emin) if emin else val
    return dict(table_value=val, lo=lo, hi=hi, tab_lo=tab.get(lo) if lo else None,
                tab_hi=tab.get(hi) if hi else None, emin=emin, Eyc=eyc, note=note)


# ----------------------------------------------------- quy đổi nhiều lớp
def reduce_layers(layers):
    """layers: list (E, h) từ DƯỚI lên TRÊN. Trả (Etb', Htb, steps)."""
    steps = []
    E, H = layers[0]
    steps.append(dict(E=E, t=None, h=H, k=None, H=H, Etb=E))
    for (E2, h2) in layers[1:]:
        t = E2 / E
        k = h2 / H
        Enew = E * ((1 + k * t ** (1 / 3)) / (1 + k)) ** 3
        H = H + h2
        E = Enew
        steps.append(dict(E=E2, t=t, h=h2, k=k, H=H, Etb=E))
    return E, H, steps


def ech_ratio_standard(hd, a):
    """Ech/E1 từ H/D và a=E0/E1.  H/D>2: công thức Bacberơ E.1; ngược lại Burmister số (≈Hình 2)."""
    if hd > 2.0:
        return 1.05 * a / ((1 + a) / math.sqrt(1 + 4 * hd ** 2 * a ** (-0.67)) + a)
    from .burmister import ech_ratio
    return float(ech_ratio(hd, a))


def equivalent(layers, E0, D):
    """Quy đổi các lớp (dưới→trên) + nền E0 thành Ech. Trả dict đầy đủ các bước."""
    Etb_p, H, steps = reduce_layers(layers)
    hd = H / D
    single = len(layers) == 1
    # chỉ 1 lớp trên nền: đã là hệ 2 lớp, không đổi tầng nên không nhân β
    b = 1.0 if single else beta(hd)
    Etb_dc = Etb_p if single else min(b * Etb_p, max(E for E, _ in layers))
    a = E0 / Etb_dc
    r = ech_ratio_standard(hd, a)
    return dict(steps=steps, Etb_p=Etb_p, H=H, hd=hd, beta=b, Etb_dc=Etb_dc, a=a, ratio=r, single=single,
                Ech=r * Etb_dc, method="E.1 (H/D>2)" if hd > 2 else "Hình 2 (Burmister số)")


# ------------------------------------------------------------ độ võng
def check_deflection(layers, E0, D, Eyc, kdv):
    eq = equivalent([(l["Ev"], l["h"]) for l in layers], E0, D)
    need = kdv * Eyc
    return dict(eq=eq, Kdv=kdv, Eyc=Eyc, need=need, ok=eq["Ech"] >= need, ratio=eq["Ech"] / need)


# ------------------------------------------------------------ cắt trượt
def tau_av(H_cm, phi):
    pts = TAV_100
    if phi <= pts[0][0]:
        s = pts[0][1]
    elif phi >= pts[-1][0]:
        s = pts[-1][1]
    else:
        s = interp(phi, pts)
    return s * H_cm / 100.0


def tau_ax_ratio(hd, e1e2, phi):
    from .stress2 import tau_ax_over_p
    t, _ = tau_ax_over_p(hd, e1e2, phi)
    return float(t)


def k2_shear(Ntt):
    for lim, v in K2_SHEAR:
        if Ntt < lim:
            return v
    return 0.6


def check_shear(layers, E0, D, p, c, phi, soil, Ntt, kku, k1=0.6):
    eq = equivalent([(l["Et"], l["h"]) for l in layers], E0, D)
    e1e2 = eq["Etb_dc"] / E0
    # Hình 4 (H/D 0,4–2) / Hình 5 (0,4–4)
    taup = tau_ax_ratio(eq["hd"], e1e2, phi)
    tax = taup * p
    tav = tau_av(eq["H"], phi)
    K2 = k2_shear(Ntt)
    K3 = K3_SOIL[soil]
    ctt = c * k1 * K2 * K3
    lhs = tax + tav
    rhs = ctt / kku
    return dict(eq=eq, e1e2=e1e2, taup=taup, tax=tax, tav=tav, K1=k1, K2=K2, K3=K3, c=c, phi=phi, Ctt=ctt,
                Kku=kku, lhs=lhs, rhs=rhs, ok=lhs <= rhs, ratio=rhs / lhs if lhs > 0 else float("inf"))


K3_LAYER = 1.5   # lớp vật liệu kém dính: lấy như đất dính, thiên về an toàn


def check_shear_layers(layers, E0, D, p, Ntt, kku, k1=0.6):
    """Cắt trượt trong lớp vật liệu kém dính (TCCS 38, 9.3.2): lớp có nhập c, φ.
    E1 = Etb (đã nhân β) của các lớp nằm trên; E2 = Ech trên mặt lớp đó; c, φ của lớp."""
    out = []
    for i, L in enumerate(layers):
        c, phi = L.get("c") or 0, L.get("phi") or 0
        if c <= 0 or phi <= 0 or i == len(layers) - 1:
            continue
        above = layers[i + 1:]
        Ea_p, H, steps_a = reduce_layers([(t["Et"], t["h"]) for t in above])
        hd = H / D
        single = len(above) == 1
        b = 1.0 if single else beta(hd)
        E1 = Ea_p if single else min(b * Ea_p, max(t["Et"] for t in above))
        top = equivalent([(t["Et"], t["h"]) for t in layers[:i + 1]], E0, D)
        E2 = top["Ech"]
        taup = tau_ax_ratio(hd, E1 / E2, phi)
        tax = taup * p
        tav = tau_av(H, phi)
        K2 = k2_shear(Ntt)
        K3 = L.get("K3") or K3_LAYER
        ctt = c * k1 * K2 * K3
        lhs, rhs = tax + tav, ctt / kku
        out.append(dict(index=i, name=L["name"], steps_a=steps_a, Etb_p=Ea_p, H=H, hd=hd, beta=b, single=single,
                        E1=E1, below=top, E2=E2, e1e2=E1 / E2, taup=taup, tax=tax, tav=tav, c=c, phi=phi,
                        K1=k1, K2=K2, K3=K3, Ctt=ctt, Kku=kku, lhs=lhs, rhs=rhs, ok=lhs <= rhs,
                        ratio=rhs / lhs if lhs > 0 else float("inf")))
    return out


# ------------------------------------------------------------- kéo uốn
def sigma_ku_surface(h1, E1, Echm, D):
    """E.2 / E.3 — tầng mặt (Hình 7)."""
    htd = 1.1 * h1 * (E1 / Echm) ** (1 / 3)
    return 4 / math.pi * (h1 / D) * (E1 / Echm) * (1 - 2 / math.pi * math.atan(htd / D)) * math.atan(D / htd) ** 2


def sigma_ku_base(h, E1, E2, E3, D):
    """E.4 — lớp móng liền khối (Hình 8). E3 = Ech.m."""
    num = 1.29 * (E1 / E2) ** (-0.185) * (D / h) - 0.203 * E2 / E1 - 0.283
    return num / (9.3 * E3 / E2 + 0.83)


def k1_fatigue(kind, Ne):
    if kind in ("btn1", "btn2"):
        return 11.11 / Ne ** 0.22
    if kind == "da_vc":
        return 2.86 / Ne ** 0.11
    if kind == "dat_vc":
        return 2.22 / Ne ** 0.11
    return None


def check_flexural(layers, E0, D, p, kb, Ntt, q, Ne_surface, kku):
    """layers: dưới→trên; mỗi lớp: Eku, h, Rku, ku_type, tier ('mat'|'mong'). Kiểm lớp có ku_type != none."""
    out = []
    for i, L in enumerate(layers):
        if L.get("ku_type", "none") == "none":
            continue
        above = layers[i + 1:]
        below = layers[:i]
        # Ech.m dưới đáy lớp
        if below:
            eq = equivalent([(b["Eku"], b["h"]) for b in below], E0, D)
            Echm = eq["Ech"]
        else:
            eq = None
            Echm = E0
        if L["tier"] == "mat":
            top = layers[i:]
            h1 = sum(t["h"] for t in top)
            E1 = sum(t["Eku"] * t["h"] for t in top) / h1
            sig = sigma_ku_surface(h1, E1, Echm, D)
            ctx = dict(h1=h1, E1=E1, hd=h1 / D, E1_Echm=E1 / Echm, formula="E.2 (Hình 7)")
        else:
            if not above:
                continue
            ha = sum(t["h"] for t in above)
            E1 = sum(t["Eku"] * t["h"] for t in above) / ha
            h1 = ha + L["h"]
            E2 = L["Eku"]
            sig = sigma_ku_base(h1, E1, E2, Echm, D)
            ctx = dict(h1=h1, ha=ha, E1=E1, E2=E2, E3=Echm, hd=h1 / D, E1_E2=E1 / E2, E2_Echm=E2 / Echm,
                       formula="E.4 (Hình 8)")
        sigma = sig * p * kb
        # K1 theo Ne của thời hạn thiết kế lớp
        kind = L["ku_type"]
        life = 10 if kind == "btn2" else 15
        Ne_l = ne_years(Ntt, q, life) if kind == "btn2" else Ne_surface
        k1 = k1_fatigue(kind, Ne_l)
        k2 = 0.8 if kind == "btn2" else 1.0
        Rtt = k1 * k2 * L["Rku"]
        rhs = Rtt / kku
        out.append(dict(index=i, name=L["name"], tier=L["tier"], below=eq, Echm=Echm, ctx=ctx, sig_unit=sig,
                        Kb=kb, p=p, sigma=sigma, kind=kind, Ne_used=Ne_l, K1=k1, K2=k2, Rku=L["Rku"], Rtt=Rtt,
                        Kku=kku, rhs=rhs, ok=sigma <= rhs, ratio=rhs / sigma))
    return out


# ------------------------------------------------------------- toàn bộ
def solve_alternative(alt, common, tr, eyc):
    """alt: dict phương án {name, layers[...]}; common: tham số chung."""
    layers = alt["layers"]  # dưới→trên
    D, p = common["D"], common["p"]
    E0 = common["E0"]
    kdv = K_DV[common["reliability"]]
    kku = K_KU[common["reliability"]]
    surf_h = sum(l["h"] for l in layers if l.get("tier") == "mat")
    res = {}
    res["deflection"] = check_deflection(layers, E0, D, eyc["Eyc"], kdv)
    res["shear"] = check_shear(layers, E0, D, p, common["c"], common["phi"], common["soil"], tr["Ntt"], kku)
    res["shear_layers"] = check_shear_layers(layers, E0, D, p, tr["Ntt"], kku)
    res["flexural"] = check_flexural(layers, E0, D, p, common["Kb"], tr["Ntt"], tr["q"], tr["Ne"], kku)
    minh = next(v for lim, v in F1 if tr["Ne"] >= lim)
    res["surface_min"] = dict(h=surf_h, min=minh, ok=surf_h >= minh)
    res["all_ok"] = (res["deflection"]["ok"] and res["shear"]["ok"] and all(f["ok"] for f in res["flexural"])
                     and all(s["ok"] for s in res["shear_layers"]))
    return res
