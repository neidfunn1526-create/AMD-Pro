import io
import json
import os
import sys
import tempfile

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

ADMIN_CODE = "ADMIN-TEST-CODE-2026"


@pytest.fixture(autouse=True)
def fresh_env(tmp_path, monkeypatch):
    """Mỗi test một CSDL SQLite riêng + tài khoản quản trị cố định."""
    from admpro import auth
    from admpro import store as _store
    monkeypatch.setenv("ADMPRO_DB", str(tmp_path / "t.db"))
    monkeypatch.setenv("ADMPRO_ADMIN_CODE", ADMIN_CODE)
    monkeypatch.setenv("ADMPRO_SECRET", "test-secret-" + "x" * 32)
    monkeypatch.setenv("ADMPRO_AUTH", "on")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("VERCEL", raising=False)
    _store.reset()
    auth.reset_bootstrap()
    yield
    _store.reset()


class Client:
    """Gọi thẳng ứng dụng WSGI (không mở cổng), giữ cookie như trình duyệt."""

    def __init__(self, ip="10.0.0.1"):
        from admpro.wsgi import app
        self.app, self.cookies, self.ip = app, {}, ip

    def call(self, method, path, body=None, headers=None):
        raw = json.dumps(body).encode() if body is not None else b""
        path, _, qs = path.partition("?")
        env = {"REQUEST_METHOD": method, "PATH_INFO": path, "QUERY_STRING": qs, "CONTENT_LENGTH": str(len(raw)),
               "wsgi.input": io.BytesIO(raw), "REMOTE_ADDR": self.ip, "wsgi.url_scheme": "http", "HTTP_HOST": "testserver"}
        if self.cookies:
            env["HTTP_COOKIE"] = "; ".join(f"{k}={v}" for k, v in self.cookies.items())
        for k, v in (headers or {}).items():
            env["HTTP_" + k.upper().replace("-", "_")] = v
        out = {}

        def start(status, hdrs):
            out["status"] = int(status.split()[0])
            out["headers"] = {}
            for k, v in hdrs:
                if k == "Set-Cookie":
                    name, _, rest = v.partition("=")
                    val = rest.split(";")[0]
                    if val:
                        self.cookies[name] = val
                    else:
                        self.cookies.pop(name, None)
                    out.setdefault("set_cookie", []).append(v)
                else:
                    out["headers"][k] = v

        out["body"] = b"".join(self.app(env, start))
        try:
            out["json"] = json.loads(out["body"])
        except ValueError:
            out["json"] = None
        return out

    def login(self, code):
        return self.call("POST", "/api/auth/login", {"code": code})


@pytest.fixture
def client():
    return Client()


@pytest.fixture
def admin(client):
    r = client.login(ADMIN_CODE)
    assert r["status"] == 200, r["body"]
    return client


@pytest.fixture
def make_student(admin):
    """Tạo sinh viên qua API quản trị, trả (id, mã)."""
    def make(name="Sinh viên A", **kw):
        r = admin.call("POST", "/api/admin/users", dict(name=name, **kw))
        assert r["status"] == 201, r["body"]
        return r["json"]["user"]["id"], r["json"]["code"]
    return make


@pytest.fixture(scope="session", autouse=True)
def _tmp():
    tempfile.gettempdir()
