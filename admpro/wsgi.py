"""Ứng dụng WSGI thuần (không cần framework): dùng chung cho Vercel, Docker/gunicorn và chạy cục bộ.

    gunicorn admpro.wsgi:app          # máy chủ production
    python -m admpro                  # chạy cục bộ

Điểm cuối (xem README):
    công khai : GET /api/health · POST /api/auth/login · POST /api/auth/logout
    đăng nhập : GET /api/auth/me · /api/options · /api/defaults … · POST /api/class · /api/calc · /api/docx
    quản trị  : /api/admin/*
Các đường dẫn khác được phục vụ từ thư mục public/ (trên Vercel, CDN đã phục vụ sẵn phần này).
"""
import logging
import mimetypes
import os

from . import auth, routes_admin, routes_auth, routes_core
from . import store as _store
from .web import HttpError, Request, Response, Router, json_response

log = logging.getLogger("admpro")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUBLIC_DIR = os.path.realpath(os.path.join(ROOT, "public"))

SECURITY_HEADERS = [
    ("X-Content-Type-Options", "nosniff"),
    ("X-Frame-Options", "DENY"),
    ("Referrer-Policy", "no-referrer"),
]
STATUS = {200: "OK", 201: "Created", 308: "Permanent Redirect", 400: "Bad Request", 401: "Unauthorized", 403: "Forbidden",
          404: "Not Found", 405: "Method Not Allowed", 411: "Length Required", 413: "Payload Too Large",
          429: "Too Many Requests", 500: "Internal Server Error", 503: "Service Unavailable"}

ROUTER = Router()
for _mod in (routes_core, routes_auth, routes_admin):
    _mod.register(ROUTER)


def _dispatch(req):
    func, access, params = ROUTER.match(req.method, req.path)
    if req.method not in ("GET", "HEAD") and not req.same_origin():
        raise HttpError(403, "Yêu cầu từ nguồn không hợp lệ.")
    if access != "public":
        req.user = auth.current_user(req)
        if req.user is None:
            raise HttpError(401, "Cần đăng nhập.", login=True)
        if access == "admin" and req.user["role"] != "admin":
            raise HttpError(403, "Chỉ quản trị viên được dùng chức năng này.")
    return func(req, **params)


def _static(path):
    rel = "index.html" if path in ("", "/") else path.lstrip("/")
    full = os.path.realpath(os.path.join(PUBLIC_DIR, rel))
    if full != PUBLIC_DIR and not full.startswith(PUBLIC_DIR + os.sep):
        raise HttpError(404, "Không tìm thấy trang.")
    if os.path.isdir(full):
        if not path.endswith("/"):
            return Response(b"", 308, "text/plain", {"Location": path + "/"})
        full = os.path.join(full, "index.html")
    if not os.path.isfile(full):
        raise HttpError(404, "Không tìm thấy trang.")
    ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"
    if ctype.startswith("text/") or ctype in ("application/javascript", "application/json"):
        ctype += "; charset=utf-8"
    with open(full, "rb") as f:
        body = f.read()
    return Response(body, 200, ctype, {"Cache-Control": "public, max-age=3600" if full.endswith((".svg", ".png", ".ico", ".woff2")) else "no-cache"})


def app(environ, start_response):
    req = Request(environ)
    try:
        if req.path.startswith("/api/"):
            resp = _dispatch(req)
        elif req.method in ("GET", "HEAD"):
            resp = _static(req.path)
        else:
            raise HttpError(405, "Phương thức không được hỗ trợ.")
    except HttpError as e:
        resp = json_response(dict(error=str(e), **e.extra), e.code)
    except _store.ConfigError as e:
        log.error("Cấu hình: %s", e)
        resp = json_response(dict(error=str(e), config=True), 503)
    except Exception:
        log.exception("Lỗi không lường trước")
        resp = json_response(dict(error="Lỗi máy chủ."), 500)
    headers = [("Content-Type", resp.ctype), ("Content-Length", str(len(resp.body)))] + SECURITY_HEADERS
    headers += list(resp.headers.items()) + [("Set-Cookie", c) for c in req.set_cookies]
    start_response(f"{resp.status} {STATUS.get(resp.status, 'Error')}", headers)
    return [b""] if req.method == "HEAD" else [resp.body]


application = app      # tên mà một số nền tảng tìm
