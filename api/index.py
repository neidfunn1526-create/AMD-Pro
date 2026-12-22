"""Điểm vào cho Vercel (Python runtime): mọi đường dẫn /api/* được vercel.json chuyển về đây."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from admpro.wsgi import app  # noqa: E402,F401  (Vercel tìm biến `app`)
