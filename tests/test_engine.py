"""Đối chiếu động cơ tính với ví dụ D.1 trong TCCS 38:2022 và bài mẫu đã kiểm chứng."""
import pytest

from admpro import engine as E


def layer(name, h, Ev, Et, Eku, Rku=0, kt="none", tier="mong"):
    return dict(name=name, h=h, Ev=Ev, Et=Et, Eku=Eku, Rku=Rku, ku_type=kt, tier=tier)


COMMON = dict(D=33.0, p=0.6, Kb=0.85, E0=46.0, c=0.038, phi=27.0,
              soil="Đất dính (sét, á sét, á cát...)", reliability=0.95)


@pytest.fixture(scope="module")
def d1():
    tr = dict(Ntt=573.0, q=0.06, Ne=E.ne_years(573.0, 0.06, 15))
    eyc = E.eyc_required(573.0, "A1", 100, "Cấp II")
    alt = dict(name="D.1", layers=[
        layer("CPDD II", 18, 250, 250, 250),
        layer("CPDD I", 17, 300, 300, 300),
        layer("Đá GCXM", 14, 600, 600, 600, 0.8, "da_vc", "mong"),
        layer("BTN 19", 8, 350, 250, 1600, 2.0, "btn1", "mat"),
        layer("BTN 12,5", 6, 420, 300, 1800, 2.8, "btn1", "mat"),
    ])
    return tr, eyc, E.solve_alternative(alt, COMMON, tr, eyc)


def test_d1_traffic_and_eyc(d1):
    tr, eyc, _ = d1
    assert tr["Ne"] == pytest.approx(2.16e6, rel=0.01)       # TCCS 38 ví dụ D.1: 2,16·10^6
    assert eyc["Eyc"] == pytest.approx(180.0, abs=1.0)        # nội suy tuyến tính Bảng 9


def test_d1_deflection(d1):
    _, _, r = d1
    d = r["deflection"]
    assert d["eq"]["Etb_p"] == pytest.approx(356.3, rel=0.01)
    assert d["eq"]["Etb_dc"] == pytest.approx(429.7, rel=0.01)
    assert d["eq"]["Ech"] == pytest.approx(219.1, rel=0.03)
    assert d["need"] == pytest.approx(210.6, rel=0.01)
    assert d["ok"]


def test_d1_shear(d1):
    _, _, r = d1
    s = r["shear"]
    assert s["eq"]["Etb_dc"] == pytest.approx(399.4, rel=0.01)
    assert s["Ctt"] == pytest.approx(0.027, rel=0.05)
    assert s["lhs"] < s["rhs"]


def test_d1_flexural_btn_layers(d1):
    _, _, r = d1
    by_name = {f["name"]: f for f in r["flexural"]}
    assert by_name["BTN 12,5"]["Echm"] == pytest.approx(240.2, rel=0.02)
    assert by_name["BTN 19"]["Echm"] == pytest.approx(187.1, rel=0.03)
    assert all(f["ok"] for f in r["flexural"])


def test_homework_traffic():
    veh = [
        dict(name="Xe con", n=365),
        dict(name="Xe buýt nhỏ", Pf=26.4, Pr=45.2, n_rear=1, wheel="Cụm bánh đôi", n=389),
        dict(name="Xe tải nhẹ", Pf=18.0, Pr=56.0, n_rear=1, wheel="Cụm bánh đôi", n=753),
        dict(name="Xe tải vừa", Pf=25.8, Pr=69.6, n_rear=1, wheel="Cụm bánh đôi", n=437),
        dict(name="Xe tải nặng I", Pf=48.2, Pr=100.0, n_rear=1, wheel="Cụm bánh đôi", n=146),
        dict(name="Xe tải nặng II", Pf=45.2, Pr=94.2, n_rear=2, wheel="Cụm bánh đôi", spacing=1.4, n=340),
    ]
    t = E.traffic(veh, q=0.06, years=15, fL=0.35)
    assert t["Ntk"] == pytest.approx(999, rel=0.01)
    assert t["Ntt"] == pytest.approx(350, rel=0.01)
    assert t["Ne"] == pytest.approx(1.31e6, rel=0.02)
    eyc = E.eyc_required(t["Ntt"], "A1", 100, "Cấp II")
    assert eyc["Eyc"] == pytest.approx(169.0, abs=1.0)
