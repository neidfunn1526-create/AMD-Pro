"""Ứng dụng WSGI thuần (không cần framework): dùng chung cho Vercel, Docker/gunicorn và chạy cục bộ.

    gunicorn admpro.wsgi:app          # máy chủ production
    python -m admpro                  # chạy cục bộ

Điểm cuối:
    GET  /api/health | /api/options | /api/defaults | /api/materials | /api/ranges | /api/soils | /api/k65
    POST /api/class | /api/calc | /api/docx
Các đường dẫn khác được phục vụ từ thư mục public/ (trên Vercel, CDN đã phục vụ sẵn phần này).
"""
import json
import logging
import mimetypes
import os
import traceback
from urllib.parse import quote

from . import __version__, service

log = logging.getLogger("admpro")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUBLIC_DIR = os.path.join(ROOT, "public")
MAX_BODY = int(os.environ.get("ADMPRO_MAX_BODY", 2 * 1024 * 1024))       # 2 MB là quá đủ cho một bộ số liệu
DEBUG = os.environ.get("ADMPRO_DEBUG", "").lower() in ("1", "true", "yes")

JSON = "application/json; charset=utf-8"
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
SECURITY_HEADERS = [
    ("X-Content-Type-Options", "nosniff"),
    ("X-Frame-Options", "DENY"),
    ("Referrer-Policy", "no-referrer"),
]
STATUS = {200: "OK", 400: "Bad Request", 404: "Not Found", 405: "Method Not Allowed",
          411: "Length Required", 413: "Payload Too Large", 500: "Internal Server Error"}


class HttpError(Exception):
    def __init__(self, code, message, **extra):
        super().__init__(message)
        self.code, self.extra = code, extra


def _json(obj):
    return json.dumps(obj, ensure_ascii=False).encode()


def _read_json(environ):
    try:
        n = int(environ.get("CONTENT_LENGTH") or 0)
    except ValueError:
        raise HttpError(400, "Content-Length không hợp lệ.") from None
    if n <= 0:
        raise HttpError(411, "Thiếu nội dung yêu cầu.")
    if n > MAX_BODY:
        raise HttpError(413, "Dữ liệu gửi lên quá lớn.")
    try:
        data = json.loads(environ["wsgi.input"].read(n).decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise HttpError(400, "Nội dung yêu cầu không phải JSON hợp lệ.") from None
    if not isinstance(data, dict):
        raise HttpError(400, "Nội dung yêu cầu phải là một đối tượng JSON.")
    return data


# ---- tuyến API -------------------------------------------------------------
def _get_api(name):
    if name == "health":
        return 200, JSON, _json(dict(status="ok", version=__version__)), {"Cache-Control": "no-store"}
    if name == "options":
        return 200, JSON, service.options_json(), {"Cache-Control": "public, max-age=300"}
    body = service.data_bytes(name)
    if body is None:
        raise HttpError(404, "Không có điểm cuối này.")
    return 200, JSON, body, {"Cache-Control": "public, max-age=300"}


def _post_api(name, environ):
    inp = _read_json(environ)
    hdr = {"Cache-Control": "no-store"}
    try:
        if name == "class":
            return 200, JSON, service.classify(inp), hdr
        if name == "calc":
            return 200, JSON, service.calc_json(inp), hdr
        if name == "docx":
            data, fname = service.docx_bytes(inp)
            hdr["Content-Disposition"] = f"attachment; filename=\"BTL_ao_duong.docx\"; filename*=UTF-8''{quote(fname)}"
            return 200, DOCX, data, hdr
    except service.InputError as e:
        raise HttpError(400, str(e), issues=e.issues) from e
    except HttpError:
        raise
    except Exception as e:                      # lỗi tính toán: báo cho người dùng, ghi log đầy đủ
        log.exception("Lỗi khi xử lý /api/%s", name)
        extra = dict(trace=traceback.format_exc()) if DEBUG else {}
        raise HttpError(400, str(e), **extra) from e
    raise HttpError(404, "Không có điểm cuối này.")


# ---- tệp tĩnh --------------------------------------------------------------
def _static(path):
    rel = "index.html" if path in ("", "/") else path.lstrip("/")
    full = os.path.realpath(os.path.join(PUBLIC_DIR, rel))
    if not full.startswith(os.path.realpath(PUBLIC_DIR) + os.sep) or not os.path.isfile(full):
        raise HttpError(404, "Không tìm thấy trang.")
    ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"
    if ctype.startswith("text/") or ctype in ("application/javascript", "application/json"):
        ctype += "; charset=utf-8"
    with open(full, "rb") as f:
        body = f.read()
    cache = "no-cache" if full.endswith(".html") else "public, max-age=3600"
    return 200, ctype, body, {"Cache-Control": cache}


def app(environ, start_response):
    method = environ.get("REQUEST_METHOD", "GET").upper()
    path = environ.get("PATH_INFO", "/") or "/"
    try:
        if path.startswith("/api/"):
            name = path[5:].strip("/")
            if method == "GET":
                code, ctype, body, extra = _get_api(name)
            elif method == "POST":
                code, ctype, body, extra = _post_api(name, environ)
            else:
                raise HttpError(405, "Phương thức không được hỗ trợ.")
        elif method in ("GET", "HEAD"):
            code, ctype, body, extra = _static(path)
        else:
            raise HttpError(405, "Phương thức không được hỗ trợ.")
    except HttpError as e:
        code, ctype, extra = e.code, JSON, {"Cache-Control": "no-store"}
        body = _json(dict(error=str(e), **e.extra))
    except Exception:
        log.exception("Lỗi không lường trước")
        code, ctype, extra = 500, JSON, {"Cache-Control": "no-store"}
        body = _json(dict(error="Lỗi máy chủ."))
    headers = [("Content-Type", ctype), ("Content-Length", str(len(body)))] + SECURITY_HEADERS + list(extra.items())
    start_response(f"{code} {STATUS.get(code, 'Error')}", headers)
    return [b""] if method == "HEAD" else [body]


application = app      # tên mà một số nền tảng tìm
