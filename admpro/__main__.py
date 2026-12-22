"""Chạy cục bộ:  python -m admpro [--host 127.0.0.1] [--port 8765] [--no-browser]"""
import argparse
import logging
import os
import webbrowser
from socketserver import ThreadingMixIn
from wsgiref.simple_server import WSGIRequestHandler, WSGIServer, make_server

from . import auth
from . import store as _store
from .wsgi import app


class ThreadedServer(ThreadingMixIn, WSGIServer):
    daemon_threads = True
    # Windows cho phép hai chương trình cùng nghe một cổng nếu bật SO_REUSEADDR → request rơi nhầm vào bản cũ.
    allow_reuse_address = os.name != "nt"


class QuietHandler(WSGIRequestHandler):
    def log_message(self, *args):
        pass


def main():
    ap = argparse.ArgumentParser(prog="python -m admpro", description="ADM-Pro: máy chủ phát triển cục bộ")
    ap.add_argument("--host", default=os.environ.get("HOST", "127.0.0.1"))
    ap.add_argument("--port", type=int, default=int(os.environ.get("PORT", 8765)))
    ap.add_argument("--no-browser", action="store_true", help="không tự mở trình duyệt")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    if auth.auth_enabled():
        try:
            auth.bootstrap()                # tạo/đồng bộ tài khoản quản trị (in mã tạm nếu chưa đặt ADMPRO_ADMIN_CODE)
        except _store.ConfigError as e:
            raise SystemExit(f"Lỗi cấu hình: {e}") from None
    else:
        print("!! ADMPRO_AUTH=off — đăng nhập đang TẮT (chỉ dùng cục bộ).", flush=True)
    try:
        srv = make_server(a.host, a.port, app, server_class=ThreadedServer, handler_class=QuietHandler)
    except OSError as e:
        raise SystemExit(f"Cổng {a.port} đang bị chương trình khác dùng ({e}). Hãy tắt nó hoặc chạy: python -m admpro --port {a.port + 1}") from None
    url = f"http://{'127.0.0.1' if a.host in ('0.0.0.0', '') else a.host}:{a.port}/"
    print("Đang chạy tại", url, "- nhấn Ctrl+C để dừng", flush=True)
    if not a.no_browser:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
