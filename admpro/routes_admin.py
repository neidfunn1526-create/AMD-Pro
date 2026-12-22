"""Quản trị: người dùng/mã đăng nhập, thống kê, nhật ký. Mọi điểm cuối ở đây yêu cầu vai trò admin."""
import datetime as dt

from . import auth
from . import store as _store
from .web import HttpError, json_response

MAX_BULK = 500


# ---- kiểm tra dữ liệu vào ------------------------------------------------------
def _text(v, field, maxlen, required=False):
    v = ("" if v is None else str(v)).strip()
    if required and not v:
        raise HttpError(400, f"Thiếu {field}.")
    if len(v) > maxlen:
        raise HttpError(400, f"{field} quá dài (tối đa {maxlen} ký tự).")
    return v


def _stt(v):
    if v in (None, ""):
        return None
    try:
        n = int(v)
    except (TypeError, ValueError):
        raise HttpError(400, "STT phải là số nguyên.") from None
    if not 1 <= n <= 9999:
        raise HttpError(400, "STT phải từ 1 đến 9999.")
    return n


def _expires(v):
    """'YYYY-MM-DD' (hết hạn cuối ngày đó, giờ UTC) hoặc rỗng = không hết hạn."""
    if v in (None, ""):
        return None
    try:
        d = dt.date.fromisoformat(str(v)[:10])
    except ValueError:
        raise HttpError(400, "Ngày hết hạn phải có dạng YYYY-MM-DD.") from None
    return d.strftime("%Y-%m-%dT23:59:59Z")


def _role(v):
    if v not in ("admin", "student"):
        raise HttpError(400, "Vai trò phải là admin hoặc student.")
    return v


def public(u):
    now = _store.now()
    status = "disabled" if not u["active"] else ("expired" if u["expires_at"] and u["expires_at"] <= now else "active")
    return dict(id=u["id"], name=u["name"], mssv=u["mssv"], class_name=u["class_name"], stt=u["stt"], role=u["role"],
                source=u["source"], active=bool(u["active"]), status=status, note=u["note"], expires_at=u["expires_at"],
                created_at=u["created_at"], last_login_at=u["last_login_at"], login_count=u["login_count"],
                docx_count=u["docx_count"], code_hint=u["code_hint"])


def _new_code():
    st = _store.get()
    for _ in range(20):
        code = auth.generate_code()
        h = auth.hash_code(code)
        if st.user_by_hash(h) is None:
            return code, h
    raise HttpError(500, "Không sinh được mã duy nhất, hãy thử lại.")


def _target(uid):
    u = _store.get().user_by_id(uid)
    if not u:
        raise HttpError(404, "Không tìm thấy người dùng.")
    return u


# ---- điểm cuối --------------------------------------------------------------------
def stats(req):
    return json_response(_store.get().stats())


def list_users(req):
    q = req.query
    rows = _store.get().list_users(q.get("q", "").strip(), q.get("role", ""), q.get("status", ""))
    return json_response(dict(users=[public(u) for u in rows]))


def create_user(req):
    b = req.json()
    st = _store.get()
    code, h = _new_code()
    uid = st.create_user(
        code_hash=h, code_hint=auth.hint(code), name=_text(b.get("name"), "họ tên", 100, True),
        mssv=_text(b.get("mssv"), "MSSV", 30), class_name=_text(b.get("class_name"), "lớp", 30), stt=_stt(b.get("stt")),
        role=_role(b.get("role", "student")), note=_text(b.get("note"), "ghi chú", 300), expires_at=_expires(b.get("expires_at")))
    st.log("user_create", req.user["id"], f"#{uid} {b.get('name')}", req.ip)
    return json_response(dict(user=public(st.user_by_id(uid)), code=code), 201)


def bulk_create(req):
    b = req.json()
    rows = b.get("rows")
    if not isinstance(rows, list) or not rows:
        raise HttpError(400, "Danh sách trống.")
    if len(rows) > MAX_BULK:
        raise HttpError(400, f"Tối đa {MAX_BULK} dòng mỗi lần.")
    exp = _expires(b.get("expires_at"))
    parsed = []
    for i, r in enumerate(rows, 1):                     # kiểm tra hết trước khi ghi để không tạo dở dang
        try:
            parsed.append(dict(name=_text(r.get("name"), "họ tên", 100, True), mssv=_text(r.get("mssv"), "MSSV", 30),
                               class_name=_text(r.get("class_name"), "lớp", 30), stt=_stt(r.get("stt"))))
        except HttpError as e:
            raise HttpError(400, f"Dòng {i}: {e}") from None
    st, out = _store.get(), []
    for r in parsed:
        code, h = _new_code()
        uid = st.create_user(code_hash=h, code_hint=auth.hint(code), expires_at=exp, **r)
        out.append(dict(id=uid, code=code, **r))
    st.log("user_bulk", req.user["id"], f"{len(out)} tài khoản", req.ip)
    return json_response(dict(created=out), 201)


def update_user(req, id):
    st, u, b = _store.get(), _target(id), req.json()
    changes = {}
    if "name" in b:
        changes["name"] = _text(b["name"], "họ tên", 100, True)
    if "mssv" in b:
        changes["mssv"] = _text(b["mssv"], "MSSV", 30)
    if "class_name" in b:
        changes["class_name"] = _text(b["class_name"], "lớp", 30)
    if "stt" in b:
        changes["stt"] = _stt(b["stt"])
    if "note" in b:
        changes["note"] = _text(b["note"], "ghi chú", 300)
    if "expires_at" in b:
        changes["expires_at"] = _expires(b["expires_at"])
    if "active" in b:
        changes["active"] = 1 if b["active"] else 0
    if "role" in b:
        changes["role"] = _role(b["role"])
    losing_admin = u["role"] == "admin" and (changes.get("active") == 0 or changes.get("role") == "student")
    if losing_admin:
        if u["id"] == req.user["id"]:
            raise HttpError(400, "Không thể tự khoá hoặc hạ quyền chính mình.")
        if u["active"] and st.count_active_admins() <= 1:
            raise HttpError(400, "Phải còn ít nhất một quản trị viên đang hoạt động.")
    st.update_user(id, changes)
    st.log("user_update", req.user["id"], f"#{id} " + ",".join(sorted(changes)), req.ip)
    return json_response(dict(user=public(st.user_by_id(id))))


def reset_code(req, id):
    st, u = _store.get(), _target(id)
    if u["source"] == "env":
        raise HttpError(400, "Tài khoản này lấy mã từ biến môi trường ADMPRO_ADMIN_CODE — hãy đổi biến đó rồi khởi động lại.")
    code, h = _new_code()
    st.set_code(id, h, auth.hint(code))
    st.log("code_reset", req.user["id"], f"#{id} {u['name']}", req.ip)
    return json_response(dict(user=public(st.user_by_id(id)), code=code))


def delete_user(req, id):
    st, u = _store.get(), _target(id)
    if u["id"] == req.user["id"]:
        raise HttpError(400, "Không thể xoá chính mình.")
    if u["role"] == "admin" and u["active"] and st.count_active_admins() <= 1:
        raise HttpError(400, "Phải còn ít nhất một quản trị viên đang hoạt động.")
    if u["source"] == "env":
        raise HttpError(400, "Tài khoản quản trị gốc (ADMPRO_ADMIN_CODE) không xoá được.")
    st.delete_user(id)
    st.log("user_delete", req.user["id"], f"#{id} {u['name']}", req.ip)
    return json_response(dict(ok=True))


def events(req):
    q = req.query
    try:
        limit = max(1, min(500, int(q.get("limit", 100))))
        uid = int(q["user_id"]) if q.get("user_id") else None
    except ValueError:
        raise HttpError(400, "Tham số không hợp lệ.") from None
    return json_response(dict(events=_store.get().events(limit, uid, q.get("kind", ""))))


def register(router):
    A = "admin"
    router.add("GET", "/api/admin/stats", stats, A)
    router.add("GET", "/api/admin/users", list_users, A)
    router.add("POST", "/api/admin/users", create_user, A)
    router.add("POST", "/api/admin/users/bulk", bulk_create, A)
    router.add("PATCH", "/api/admin/users/<int:id>", update_user, A)
    router.add("DELETE", "/api/admin/users/<int:id>", delete_user, A)
    router.add("POST", "/api/admin/users/<int:id>/reset-code", reset_code, A)
    router.add("GET", "/api/admin/events", events, A)
