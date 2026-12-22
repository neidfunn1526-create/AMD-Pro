"""Hệ đàn hồi 2 lớp (lớp trên hữu hạn h, bán không gian dưới) chịu tải tròn đều.
Lời giải Burmister bằng hàm ứng suất Love + biến đổi Hankel, tích phân số.
Quy ước: nén âm. Đơn vị tự do (E cùng đơn vị, p cùng đơn vị ứng suất, a, h cùng đơn vị dài).
"""
import numpy as np
from scipy.special import j0, j1
from scipy.integrate import quad


def _layer_funcs(m, z, h, E, nu):
    """Trả về dict các hàm cơ sở và đạo hàm của hàm ứng suất Love.
    Lớp 1 (0<=z<=h): cơ sở e^{-mz}, m z e^{-mz}, e^{-m(h-z)}, m (z-h) e^{-m(h-z)}.
    Dùng toạ độ cục bộ để tránh tràn số.
    """
    raise NotImplementedError


def _basis(m, z, h, grow):
    """4 hàm cơ sở và đạo hàm cấp 0..4 theo z. z tính từ mặt trên lớp.
    decaying: e^{-mz}, m z e^{-mz}
    growing : e^{-m(h-z)}, m (z-h) e^{-m(h-z)}   (chỉ lớp 1)
    Trả về mảng shape (ncols, 5) với cột = bậc đạo hàm.
    """
    out = []
    e = np.exp(-m * z)
    # f=e^{-mz}: f^(k) = (-m)^k e
    out.append([(-m) ** k * e for k in range(5)])
    # f=m z e^{-mz}: f^(k) = m [ z (-m)^k + k (-m)^(k-1) ] e
    out.append([m * (z * (-m) ** k + (k * (-m) ** (k - 1) if k else 0.0)) * e for k in range(5)])
    if grow:
        g = np.exp(-m * (h - z))
        # f=e^{m(z-h)}: f^(k)= m^k g
        out.append([m ** k * g for k in range(5)])
        # f=m (z-h) e^{m(z-h)}: f^(k)= m [ (z-h) m^k + k m^(k-1) ] g
        out.append([m * ((z - h) * m ** k + (k * m ** (k - 1) if k else 0.0)) * g for k in range(5)])
    return np.array(out)  # (ncols,5)


def _fields(B, m, nu, E):
    """B: (ncols,5) -> các hàm tuyến tính của hệ số: w, ur, sz, trz, sr (ma trận (ncols,))"""
    p0, p1, p2, p3 = B[:, 0], B[:, 1], B[:, 2], B[:, 3]
    k = (1 + nu) / E
    w = k * ((1 - 2 * nu) * p2 - 2 * (1 - nu) * m * m * p0)
    ur = k * m * p1
    sz = (1 - nu) * p3 - (2 - nu) * m * m * p1
    trz = m * (nu * p2 + (1 - nu) * m * m * p0)
    sr = nu * p3 + (0.5 - nu) * m * m * p1
    return w, ur, sz, trz, sr


def _solve_m(m, p, a, h, E1, nu1, E2, nu2):
    """Giải hệ cho một giá trị m. Trả về (hệ số lớp1(4), hệ số lớp2(2))."""
    L = np.zeros((6, 6))
    r = np.zeros(6)
    B1_top = _basis(m, 0.0, h, True)
    B1_bot = _basis(m, h, h, True)
    B2_top = _basis(m, 0.0, h, False)
    w, ur, sz, trz, sr = _fields(B1_top, m, nu1, E1)
    L[0, :4] = sz
    r[0] = -p * a * j1(m * a)
    L[1, :4] = trz
    r[1] = 0.0
    wb, urb, szb, trzb, srb = _fields(B1_bot, m, nu1, E1)
    w2, ur2, sz2, trz2, sr2 = _fields(B2_top, m, nu2, E2)
    L[2, :4] = szb;   L[2, 4:] = -sz2
    L[3, :4] = trzb;  L[3, 4:] = -trz2
    L[4, :4] = wb;    L[4, 4:] = -w2
    L[5, :4] = urb;   L[5, 4:] = -ur2
    c = np.linalg.solve(L, r)
    return c[:4], c[4:]


def surface_deflection(p, a, h, E1, nu1, E2, nu2):
    def f(m):
        c1, c2 = _solve_m(m, p, a, h, E1, nu1, E2, nu2)
        w, *_ = _fields(_basis(m, 0.0, h, True), m, nu1, E1)
        return float(w @ c1) * j0(0.0)
    val, _ = quad(f, 0, 60.0 / min(a, h), limit=400)
    return val


def sigma_r_bottom(p, a, h, E1, nu1, E2, nu2):
    """Ứng suất kéo (dương) theo phương r tại đáy lớp 1, trên trục đối xứng. Trả về giá trị kéo dương."""
    def f(m):
        c1, _ = _solve_m(m, p, a, h, E1, nu1, E2, nu2)
        *_, sr = _fields(_basis(m, h, h, True), m, nu1, E1)
        return float(sr @ c1)
    val, _ = quad(f, 0, 60.0 / min(a, h), limit=400)
    return -val


def ech_ratio(H_over_D, E0_over_E1, nu1=0.35, nu2=0.35, D=1.0):
    """Ech/E1 với tải p=1, D=1: tính độ võng bề mặt, quy đổi nửa không gian: w = 2 p a (1-nu^2)/Ech... theo TCVN dùng
    Ech = pi p D (1-mu^2)/(2 w) với mu=0.35 (D đường kính)."""
    a = D / 2
    h = H_over_D * D
    E1 = 1.0
    E2 = E0_over_E1
    w = surface_deflection(1.0, a, h, E1, nu1, E2, nu2)
    mu = 0.35
    # tải mềm (Burmister): w = 2 p a (1-mu^2)/Ech
    return 2 * 1.0 * a * (1 - mu ** 2) / w


if __name__ == "__main__":
    # kiểm tra: nửa không gian đồng nhất -> w = 2 p a (1-nu^2)/E
    a = 1.0
    w = surface_deflection(1.0, a, 1.0, 1.0, 0.35, 1.0, 0.35)
    print("homog w", w, "ly thuyet", 2 * a * (1 - 0.35 ** 2))
    # các điểm bạn đọc tay trong bài (H/D, E0/Etb -> Ech/Etb)
    for hd, e in [(1.94, 0.13), (1.176, 0.10), (1.51, 0.145), (1.64, 0.12), (1.42, 0.092), (0.76, 0.172)]:
        print(hd, e, round(ech_ratio(hd, e), 3))
