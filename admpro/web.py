"""Hạ tầng HTTP tối giản cho WSGI: Request, Response, Router, lỗi."""
import json
import os
import re
from http.cookies import SimpleCookie
from urllib.parse import parse_qs

MAX_BODY = int(os.environ.get("ADMPRO_MAX_BODY", 2 * 1024 * 1024))
JSON = "application/json; charset=utf-8"
DEBUG_TRACE = os.environ.get("ADMPRO_DEBUG", "").lower() in ("1", "true", "yes")


class HttpError(Exception):
    def __init__(self, code, message, **extra):
        super().__init__(message)
        self.code, self.extra = code, extra


class Request:
    def __init__(self, environ):
        self.environ = environ
        self.method = environ.get("REQUEST_METHOD", "GET").upper()
        self.path = environ.get("PATH_INFO", "/") or "/"
        self.query = {k: v[0] for k, v in parse_qs(environ.get("QUERY_STRING", "")).items()}
        self.cookies = {k: m.value for k, m in SimpleCookie(environ.get("HTTP_COOKIE", "")).items()}
        self.user = None
        self.set_cookies = []          # chuỗi Set-Cookie cần gửi kèm phản hồi
        self._json = None

    @property
    def header(self):
        return lambda name, default="": self.environ.get("HTTP_" + name.upper().replace("-", "_"), default)

    @property
    def secure(self):
        proto = self.header("X-Forwarded-Proto") or self.environ.get("wsgi.url_scheme", "http")
        return proto.split(",")[0].strip() == "https"

    @property
    def ip(self):
        """IP client. Chỉ tin header của proxy khi chạy sau proxy (Vercel / ADMPRO_TRUST_PROXY=1)."""
        if os.environ.get("VERCEL") or os.environ.get("ADMPRO_TRUST_PROXY") == "1":
            fwd = self.header("X-Real-IP") or self.header("X-Forwarded-For").split(",")[0].strip()
            if fwd:
                return fwd
        return self.environ.get("REMOTE_ADDR", "") or "unknown"

    def json(self):
        if self._json is not None:
            return self._json
        try:
            n = int(self.environ.get("CONTENT_LENGTH") or 0)
        except ValueError:
            raise HttpError(400, "Content-Length không hợp lệ.") from None
        if n <= 0:
            raise HttpError(411, "Thiếu nội dung yêu cầu.")
        if n > MAX_BODY:
            raise HttpError(413, "Dữ liệu gửi lên quá lớn.")
        try:
            data = json.loads(self.environ["wsgi.input"].read(n).decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            raise HttpError(400, "Nội dung yêu cầu không phải JSON hợp lệ.") from None
        if not isinstance(data, dict):
            raise HttpError(400, "Nội dung yêu cầu phải là một đối tượng JSON.")
        self._json = data
        return data

    def same_origin(self):
        """Chống CSRF cho yêu cầu ghi: nếu trình duyệt gửi Origin thì phải trùng Host."""
        origin = self.header("Origin")
        if not origin:
            return True
        host = self.header("X-Forwarded-Host") or self.header("Host")
        return re.sub(r"^https?://", "", origin).split("/")[0] == host.split(",")[0].strip()


class Response:
    def __init__(self, body=b"", status=200, ctype=JSON, headers=None):
        self.body, self.status, self.ctype = body, status, ctype
        self.headers = dict(headers or {})


def json_response(obj, status=200, headers=None):
    return Response(json.dumps(obj, ensure_ascii=False).encode(), status, JSON, headers or {"Cache-Control": "no-store"})


class Router:
    def __init__(self):
        self.routes = []

    def add(self, method, pattern, func, access="user"):
        """access: 'public' | 'user' (đã đăng nhập) | 'admin'. Mẫu đường dẫn hỗ trợ <int:name>."""
        ints = set(re.findall(r"<int:(\w+)>", pattern))
        rx = re.sub(r"<int:(\w+)>", lambda m: f"(?P<{m.group(1)}>[0-9]+)", pattern)
        self.routes.append((method, re.compile("^" + rx + "$"), func, access, ints))

    def match(self, method, path):
        allowed = False
        for m, rx, func, access, ints in self.routes:
            hit = rx.match(path)
            if hit:
                if m == method:
                    return func, access, {k: (int(v) if k in ints else v) for k, v in hit.groupdict().items()}
                allowed = True
        raise HttpError(405 if allowed else 404, "Phương thức không được hỗ trợ." if allowed else "Không có điểm cuối này.")
