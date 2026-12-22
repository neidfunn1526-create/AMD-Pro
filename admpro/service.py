"""Lớp dịch vụ (không phụ thuộc framework web): chuẩn hoá số liệu nhập, tính toán, dựng kết quả.

Các hàm ở đây thuần Python nên dùng được từ WSGI (Vercel/Docker), từ dòng lệnh hoặc từ test.
"""
import json
import os

from . import engine as E
from . import present, report, rules

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")


def clean(o):
    """Đổi numpy/float đặc biệt sang kiểu JSON."""
    if isinstance(o, dict):
        return {k: clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if hasattr(o, "item"):
        o = o.item()
    if isinstance(o, float) and (o != o or o in (float("inf"), float("-inf"))):
        return None
    return o


def num(x, default=None):
    if x in (None, ""):
        return default
    try:
        return float(str(x).replace(",", "."))
    except ValueError:
        raise ValueError(f"Giá trị “{x}” không phải một số. Nếu là khoảng (vd 1800-2200) hãy chọn một trị số cụ thể.") from None


def normalize_vehicles(vs):
    for v in vs:
        for k in ("Pf", "Pr", "spacing", "n"):
            v[k] = num(v.get(k))
        v["n_rear"] = int(num(v.get("n_rear"), 1) or 1)
    return vs


def normalize(inp):
    pj = inp["project"]
    for k in ("q", "fL", "D", "p", "Kb", "E0", "c", "phi", "reliability", "years", "P_tt"):
        if k in pj:
            pj[k] = num(pj[k])
    if pj["q"] > 1:          # nhập dạng %
        pj["q"] = pj["q"] / 100.0
    pj["years"] = int(pj["years"])
    pj["eyc_min_override"] = num(pj.get("eyc_min_override"))
    normalize_vehicles(inp["vehicles"])
    pj.setdefault("terrain", "dong_bang")
    for alt in inp["alternatives"]:
        for L in alt["layers"]:
            for k in ("h", "Ev", "Et", "Eku", "Rku", "c", "phi"):
                L[k] = num(L.get(k), 0.0)
            L.setdefault("ku_type", "none")
            L.setdefault("tier", "mong")
    return inp


class InputError(Exception):
    def __init__(self, issues):
        super().__init__("Số liệu nhập có %d lỗi, cần sửa trước khi tính." % len(issues))
        self.issues = issues


def compute(inp):
    bad = rules.prevalidate(inp)
    if bad:
        raise InputError(bad)
    inp = normalize(inp)
    pj = inp["project"]
    vehicles = [v for v in inp["vehicles"] if v.get("n")]
    tr = E.traffic(vehicles, P_tt=pj.get("P_tt") or 100.0, q=pj["q"], years=pj["years"], fL=pj["fL"])
    eyc = E.eyc_required(tr["Ntt"], pj["surface"], int(pj.get("P_tt") or 100), pj["road_class"], pj["eyc_min_override"])
    common = dict(D=pj["D"], p=pj["p"], Kb=pj["Kb"], E0=pj["E0"], c=pj["c"], phi=pj["phi"], soil=pj["soil"],
                  reliability=pj["reliability"])
    res = []
    for alt in inp["alternatives"]:
        bottom_up = dict(name=alt["name"], layers=list(reversed(alt["layers"])))
        res.append(E.solve_alternative(bottom_up, common, tr, eyc))
    return inp, tr, eyc, res


# ---------------------------------------------------------------------------
# Dữ liệu tĩnh (tệp JSON trong admpro/data)
# ---------------------------------------------------------------------------
_DATA_FILES = {          # tên điểm cuối -> (tệp, giá trị rỗng khi thiếu tệp)
    "defaults": ("defaults.json", None),
    "materials": ("materials.json", b"[]"),
    "ranges": ("ranges.json", None),
    "soils": ("soils.json", b"[]"),
    "k65": ("k65.json", b"{}"),    # đề cá nhân của lớp: dữ liệu riêng tư, không đưa lên git
}


def data_bytes(name):
    """Nội dung thô của tệp dữ liệu; tệp tuỳ chọn vắng mặt thì trả giá trị rỗng. None nếu tên sai."""
    if name not in _DATA_FILES:
        return None
    fname, empty = _DATA_FILES[name]
    path = os.path.join(DATA_DIR, fname)
    if os.path.exists(path):
        with open(path, "rb") as f:
            return f.read()
    if empty is None:
        raise FileNotFoundError(f"Thiếu tệp dữ liệu bắt buộc: {fname}")
    return empty


def options_json():
    return json.dumps(dict(road_classes=list(E.EYC_MIN), soils=list(E.K3_SOIL), terrains=E.TERRAINS,
                           ku_types=E.KU_TYPES, wheels=list(E.WHEEL_C2),
                           reliability=sorted(E.K_DV, reverse=True)), ensure_ascii=False).encode()


def classify(inp):
    vehicles = [v for v in normalize_vehicles(inp.get("vehicles", [])) if v.get("n")]
    return json.dumps(clean(E.classify_road(vehicles, inp.get("terrain") or "dong_bang")), ensure_ascii=False).encode()


def calc_json(inp):
    inp, tr, eyc, res = compute(inp)
    issues = rules.check_design(inp, tr, res)
    return json.dumps(clean(dict(traffic=tr, eyc=eyc, results=res, issues=issues,
                                 checklist=rules.checklist(inp, res, issues),
                                 model=present.model_html(present.build_model(inp, tr, eyc, res)))),
                      ensure_ascii=False).encode()


def docx_bytes(inp):
    """Trả (nội dung .docx, tên tệp gợi ý)."""
    inp, tr, eyc, res = compute(inp)
    data = report.build(inp, tr, eyc, res, [a["name"] for a in inp["alternatives"]])
    who = (inp["info"].get("svth") or "BTL").replace(" ", "_")
    return data, f"BTL_ao_duong_{who}.docx"


def k65_for(user, raw):
    """Đề cá nhân chứa tên cả lớp: quản trị viên thấy hết; sinh viên chỉ thấy dòng STT của mình (không có STT thì không thấy gì)."""
    if user and user.get("role") == "admin":
        return raw
    try:
        d = json.loads(raw)
    except ValueError:
        return b"{}"
    stt = user.get("stt") if user else None
    if not d.get("rows") or stt is None:
        return b"{}"
    d["rows"] = [r for r in d["rows"] if r.get("stt") == stt]
    return json.dumps(d, ensure_ascii=False).encode()
