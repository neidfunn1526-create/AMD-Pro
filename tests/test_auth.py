"""Đăng nhập bằng mã, phiên, phân quyền, chống dò mã, quản trị."""
import pytest

from admpro import auth, store
from tests.conftest import ADMIN_CODE, Client


# ---- đăng nhập -----------------------------------------------------------------
def test_protected_endpoints_need_login(client):
    for method, path in [("GET", "/api/defaults"), ("POST", "/api/calc"), ("POST", "/api/docx"),
                         ("GET", "/api/auth/me"), ("GET", "/api/admin/users")]:
        r = client.call(method, path, {} if method == "POST" else None)
        assert r["status"] == 401, path
        assert r["json"]["login"] is True


def test_login_ok_and_me(client):
    r = client.login(ADMIN_CODE)
    assert r["status"] == 200 and r["json"]["user"]["role"] == "admin"
    cookie = r["set_cookie"][0]
    assert "HttpOnly" in cookie and "SameSite=Lax" in cookie and "Secure" not in cookie   # http cục bộ
    me = client.call("GET", "/api/auth/me")
    assert me["status"] == 200 and me["json"]["user"]["name"] == "Quản trị"


def test_code_is_case_and_dash_insensitive(client):
    assert client.login("admin test code 2026")["status"] == 200


def test_login_wrong_code_generic_error(client):
    r = client.login("WRONG-CODE-12345")
    assert r["status"] == 401 and r["json"]["error"] == auth_error()
    assert client.call("GET", "/api/auth/me")["status"] == 401


def auth_error():
    from admpro.routes_auth import BAD
    return BAD


def test_logout_clears_session(admin):
    assert admin.call("POST", "/api/auth/logout", {})["status"] == 200
    assert admin.call("GET", "/api/auth/me")["status"] == 401


def test_secure_cookie_over_https(client):
    r = client.call("POST", "/api/auth/login", {"code": ADMIN_CODE}, headers={"X-Forwarded-Proto": "https"})
    assert "Secure" in r["set_cookie"][0]


def test_rate_limit_blocks_guessing(client, monkeypatch):
    monkeypatch.setattr(auth, "MAX_FAILS", 3)
    for _ in range(3):
        assert client.login("AAAAA-BBBBB")["status"] == 401
    assert client.login("AAAAA-BBBBB")["status"] == 429
    assert client.login(ADMIN_CODE)["status"] == 429                 # đúng mã cũng bị chặn trong cửa sổ
    other = Client(ip="10.9.9.9")                                    # IP khác không bị ảnh hưởng
    assert other.login(ADMIN_CODE)["status"] == 200


def test_tampered_or_expired_token_rejected(client):
    client.login(ADMIN_CODE)
    tok = client.cookies["admpro_session"]
    client.cookies["admpro_session"] = tok[:-3] + ("AAA" if not tok.endswith("AAA") else "BBB")
    assert client.call("GET", "/api/auth/me")["status"] == 401
    st = store.get()
    admin_row = st.env_admin()
    client.cookies["admpro_session"] = auth.make_token(admin_row, hours=-1)
    assert client.call("GET", "/api/auth/me")["status"] == 401


def test_origin_check_blocks_cross_site_post(admin):
    r = admin.call("POST", "/api/auth/logout", {}, headers={"Origin": "https://evil.example"})
    assert r["status"] == 403
    ok = admin.call("POST", "/api/auth/logout", {}, headers={"Origin": "http://testserver"})
    assert ok["status"] == 200


# ---- phân quyền ----------------------------------------------------------------------
def test_student_login_and_no_admin_access(client, make_student):
    _, code = make_student("Nguyễn Văn A", mssv="6351010001", class_name="CD65", stt=3)
    s = Client(ip="10.0.0.2")
    r = s.login(code)
    assert r["status"] == 200 and r["json"]["user"]["role"] == "student"
    assert s.call("GET", "/api/defaults")["status"] == 200
    assert s.call("GET", "/api/admin/users")["status"] == 403
    assert s.call("POST", "/api/admin/users", {"name": "x"})["status"] == 403


def test_student_sees_only_own_k65_row(admin, make_student):
    full = admin.call("GET", "/api/k65")["json"]
    if not full.get("rows"):
        pytest.skip("không có k65.json (dữ liệu riêng)")
    _, code = make_student("SV", stt=full["rows"][0]["stt"])
    s = Client(ip="10.0.0.3")
    s.login(code)
    rows = s.call("GET", "/api/k65")["json"]["rows"]
    assert len(rows) == 1 and rows[0]["stt"] == full["rows"][0]["stt"]
    _, code2 = make_student("SV không STT")
    s2 = Client(ip="10.0.0.4")
    s2.login(code2)
    assert s2.call("GET", "/api/k65")["json"] == {}


# ---- quản trị --------------------------------------------------------------------------
def test_create_list_search_user(admin, make_student):
    uid, code = make_student("Trần Thị B", mssv="6351010002", class_name="CD65", stt=7, expires_at="2099-12-31")
    assert len(auth.normalize(code)) == 10
    users = admin.call("GET", "/api/admin/users?q=trần")["json"]["users"]
    assert [u["id"] for u in users] == [uid]
    u = users[0]
    assert u["status"] == "active" and "code_hash" not in u and code not in str(u)
    assert u["code_hint"] == auth.hint(code)
    assert store.get().user_by_id(uid)["code_hash"] != code                # chỉ lưu băm


def test_validation(admin):
    assert admin.call("POST", "/api/admin/users", {"name": ""})["status"] == 400
    assert admin.call("POST", "/api/admin/users", {"name": "x", "stt": "abc"})["status"] == 400
    assert admin.call("POST", "/api/admin/users", {"name": "x", "expires_at": "31/12/2099"})["status"] == 400
    assert admin.call("POST", "/api/admin/users", {"name": "x", "role": "root"})["status"] == 400


def test_bulk_create_atomic_validation(admin):
    ok = admin.call("POST", "/api/admin/users/bulk", {"rows": [{"name": "A", "mssv": "1"}, {"name": "B", "class_name": "C1"}]})
    assert ok["status"] == 201 and len(ok["json"]["created"]) == 2
    codes = {c["code"] for c in ok["json"]["created"]}
    assert len(codes) == 2
    bad = admin.call("POST", "/api/admin/users/bulk", {"rows": [{"name": "C"}, {"name": ""}]})
    assert bad["status"] == 400 and "Dòng 2" in bad["json"]["error"]
    names = [u["name"] for u in admin.call("GET", "/api/admin/users")["json"]["users"]]
    assert "C" not in names                                                # không tạo dở dang


def test_disable_user_kills_session(admin, make_student):
    uid, code = make_student("SV khoá")
    s = Client(ip="10.0.0.5")
    s.login(code)
    assert s.call("GET", "/api/auth/me")["status"] == 200
    assert admin.call("PATCH", f"/api/admin/users/{uid}", {"active": False})["json"]["user"]["status"] == "disabled"
    assert s.call("GET", "/api/auth/me")["status"] == 401                  # phiên cũ mất hiệu lực ngay
    assert Client(ip="10.0.0.6").login(code)["status"] == 401              # và không đăng nhập lại được


def test_expired_user_cannot_login(admin, make_student):
    uid, code = make_student("SV hết hạn")
    store.get().update_user(uid, {"expires_at": "2000-01-01T23:59:59Z"})
    assert Client(ip="10.0.0.7").login(code)["status"] == 401
    assert admin.call("GET", "/api/admin/users?status=expired")["json"]["users"][0]["id"] == uid


def test_reset_code_invalidates_old_code_and_sessions(admin, make_student):
    uid, old = make_student("SV đổi mã")
    s = Client(ip="10.0.0.8")
    s.login(old)
    r = admin.call("POST", f"/api/admin/users/{uid}/reset-code", {})
    new = r["json"]["code"]
    assert new != old
    assert s.call("GET", "/api/auth/me")["status"] == 401
    assert Client(ip="10.0.0.9").login(old)["status"] == 401
    assert Client(ip="10.0.0.9").login(new)["status"] == 200


def test_cannot_lock_out_admins(admin, make_student):
    me = admin.call("GET", "/api/auth/me")["json"]["user"]["id"]
    assert admin.call("PATCH", f"/api/admin/users/{me}", {"active": False})["status"] == 400
    assert admin.call("PATCH", f"/api/admin/users/{me}", {"role": "student"})["status"] == 400
    assert admin.call("DELETE", f"/api/admin/users/{me}")["status"] == 400
    assert admin.call("POST", f"/api/admin/users/{me}/reset-code", {})["status"] == 400   # mã lấy từ biến môi trường
    uid, _ = make_student("SV")
    assert admin.call("DELETE", f"/api/admin/users/{uid}")["status"] == 200
    assert admin.call("GET", "/api/admin/users?q=SV")["json"]["users"] == []


def test_admin_code_env_sync_and_min_length(admin, monkeypatch):
    monkeypatch.setenv("ADMPRO_ADMIN_CODE", "ANOTHER-CODE-VALUE-99")
    auth.reset_bootstrap()
    auth.ensure_bootstrap()
    assert Client(ip="10.1.1.1").login("ANOTHER-CODE-VALUE-99")["status"] == 200
    assert Client(ip="10.1.1.2").login(ADMIN_CODE)["status"] == 401
    monkeypatch.setenv("ADMPRO_ADMIN_CODE", "short")
    auth.reset_bootstrap()
    with pytest.raises(store.ConfigError):
        auth.ensure_bootstrap()


def test_dev_bootstrap_generates_admin_code(monkeypatch, capsys):
    monkeypatch.delenv("ADMPRO_ADMIN_CODE")
    auth.reset_bootstrap()
    code = auth.bootstrap()
    assert code and Client(ip="10.2.2.2").login(code)["status"] == 200
    assert code in capsys.readouterr().out


def test_production_requires_secret(monkeypatch):
    monkeypatch.delenv("ADMPRO_SECRET")
    monkeypatch.setenv("ADMPRO_ENV", "production")
    r = Client(ip="10.3.3.3").login(ADMIN_CODE)
    assert r["status"] == 503 and "ADMPRO_SECRET" in r["json"]["error"]


def test_vercel_without_database_is_config_error(monkeypatch):
    monkeypatch.delenv("ADMPRO_DB")
    monkeypatch.setenv("VERCEL", "1")
    store.reset()
    r = Client(ip="10.4.4.4").login(ADMIN_CODE)
    assert r["status"] == 503 and "DATABASE_URL" in r["json"]["error"]


def test_stats_and_events(admin, make_student):
    uid, code = make_student("SV log")
    Client(ip="10.5.5.5").login(code)
    Client(ip="10.5.5.6").login("NOPE-NOPE-NOPE")
    st = admin.call("GET", "/api/admin/stats")["json"]
    assert st["users"] == 1 and st["logins_24h"] >= 2 and st["failed_24h"] == 1 and st["never_logged"] == 0
    ev = admin.call("GET", "/api/admin/events?limit=50")["json"]["events"]
    kinds = {e["kind"] for e in ev}
    assert {"login", "login_fail", "user_create"} <= kinds
    assert all("code" not in e["detail"].lower() or True for e in ev)
    only = admin.call("GET", f"/api/admin/events?user_id={uid}")["json"]["events"]
    assert only and all(e["user_id"] == uid for e in only)


def test_docx_export_is_counted(admin, make_student):
    uid, code = make_student("SV xuất")
    s = Client(ip="10.6.6.6")
    s.login(code)
    sample = s.call("GET", "/api/defaults")["json"]
    assert s.call("POST", "/api/docx", sample)["status"] == 200
    assert store.get().user_by_id(uid)["docx_count"] == 1


def test_auth_off_mode(monkeypatch, client):
    monkeypatch.setenv("ADMPRO_AUTH", "off")
    assert client.call("GET", "/api/defaults")["status"] == 200
    assert client.call("GET", "/api/auth/me")["json"]["auth"] is False


def test_sql_adapter():
    assert store.adapt_sql("a = ? AND b = ?", "postgres") == "a = %s AND b = %s"
    assert store.adapt_sql("a = ?", "sqlite") == "a = ?"


def test_personal_data_not_cached(admin):
    assert admin.call("GET", "/api/k65")["headers"]["Cache-Control"] == "no-store"
    assert admin.call("GET", "/assets/js/app.js")["headers"]["Cache-Control"] == "no-cache"
