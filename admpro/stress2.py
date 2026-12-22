"""Ứng suất trong nền (bán không gian) của hệ 2 lớp Burmister, vector hoá trên lưới m.
Dùng cho tau_ax (toán đồ Hình 4, 5 TCCS 38): nu1=0,25 (áo đường), nu2=0,35 (nền).
Đơn vị: a = 1 (bán kính vệt bánh), p = 1. Nén âm.
"""
import numpy as np
from scipy.special import j0, j1
from .burmister import _solve_m


def coeffs(h, E1, nu1, E2, nu2, M=60.0, N=6000):
    m = np.linspace(1e-6, M, N)
    C2 = np.zeros((N, 2))
    for i, mi in enumerate(m):
        _, c2 = _solve_m(mi, 1.0, 1.0, h, E1, nu1, E2, nu2)
        C2[i] = c2
    return m, C2


def stresses_layer2(m, C2, nu2, r, zl):
    """r: bán kính, zl: độ sâu tính từ mặt nền (>0). Trả về sr, st, sz, trz."""
    # basis của lớp dưới tại độ sâu cục bộ zl (chỉ hàm suy giảm)
    e = np.exp(-m * zl)
    f = np.stack([np.stack([(-m) ** k * e for k in range(5)], 1),
                  np.stack([m * (zl * (-m) ** k + (k * (-m) ** (k - 1) if k else 0.0)) * e for k in range(5)], 1)], 1)
    # f: (N, 2 cols, 5 deriv)
    phi = np.einsum('nc,nck->nk', C2, f)  # (N,5)
    p0, p1, p2, p3 = phi[:, 0], phi[:, 1], phi[:, 2], phi[:, 3]
    nu = nu2
    J0 = j0(m * r)
    J1 = j1(m * r)
    sz = (1 - nu) * p3 - (2 - nu) * m * m * p1
    trz = m * (nu * p2 + (1 - nu) * m * m * p0)
    base = nu * (p3 - m * m * p1)
    if r > 1e-9:
        mJ1r = m * J1 / r
    else:
        mJ1r = m * m / 2
    sr = J0 * (base + m * m * p1) - mJ1r * p1
    st = J0 * base + mJ1r * p1
    g = lambda y: np.trapezoid(y, m)
    return g(sr), g(st), g(sz * J0), g(trz * J1)


def tau_active(sr, st, sz, trz, phi_deg):
    # chuyển sang nén dương
    sr, st, sz, trz = -sr, -st, -sz, -trz
    # ứng suất chính trong mặt phẳng r-z
    c = (sr + sz) / 2
    R = np.hypot((sz - sr) / 2, trz)
    s1, s3 = c + R, c - R
    s3 = min(s3, st)
    s1 = max(s1, st)
    ph = np.radians(phi_deg)
    return (s1 - s3) / (2 * np.cos(ph)) - (s1 + s3) / 2 * np.tan(ph)


def tau_ax_over_p(HD, E1E2, phi_deg, nu1=0.25, nu2=0.35):
    h = 2 * HD  # a=1
    m, C2 = coeffs(h, E1E2, nu1, 1.0, nu2)
    best = -1e9
    for zl in (0.02, 0.1, 0.25, 0.5, 1.0):
        for r in np.linspace(0, 3.0, 16):
            t = tau_active(*stresses_layer2(m, C2, nu2, r, zl), phi_deg)
            if t > best:
                best, arg = t, (r, zl)
    return best, arg


if __name__ == "__main__":
    tests = [  # H/D, E1/E2, phi, ref, nguồn
        (1.909, 8.68, 27, 0.0107, 'TCCS38 D.1 (Hình 5)'),
        (1.515, 5.87, 27, 0.021, 'TCCS38 D.2 (Hình 5)'),
        (0.485, 2.59, 40, 0.065, 'TCCS38 D.2 (Hình 4)'),
        (1.94, 7.08, 27, 0.012, 'bài tay PA1'),
        (1.64, 7.52, 27, 0.0151, 'bài tay PA2'),
    ]
    for HD, r, ph, ref, src in tests:
        t, arg = tau_ax_over_p(HD, r, ph)
        print(f"{src:22s} H/D={HD} E1/E2={r} phi={ph}: tinh={t:.4f} ref={ref} tai(r,z)={arg}")
