"""Đăng nhập bằng mã, đăng xuất, thông tin người dùng hiện tại."""
import random

from . import auth
from . import store as _store
from .web import HttpError, json_response

BAD = "Mã đăng nhập không đúng hoặc đã hết hiệu lực."


def login(req):
    st = _store.get()
    auth.ensure_bootstrap()
    code = str(req.json().get("code", ""))
    ip = req.ip
    if st.recent_attempts(ip, _store.ago(minutes=auth.FAIL_WINDOW_MIN)) >= auth.MAX_FAILS:
        raise HttpError(429, f"Nhập sai quá nhiều lần. Hãy thử lại sau {auth.FAIL_WINDOW_MIN} phút.")
    user = st.user_by_hash(auth.hash_code(code)) if len(auth.normalize(code)) >= 6 else None
    if not auth.usable(user):
        st.add_attempt(ip)
        st.log("login_fail", user["id"] if user else None,
               "tài khoản bị khoá/hết hạn" if user else "mã không tồn tại", ip)
        if random.random() < 0.05:
            st.purge_old()
        raise HttpError(401, BAD)
    st.clear_attempts(ip)
    st.touch_login(user["id"])
    st.log("login", user["id"], "", ip)
    resp = json_response(dict(user=auth.profile(user)))
    req.set_cookies.append(auth.session_cookie(auth.make_token(user), req.secure))
    return resp


def logout(req):
    req.set_cookies.append(auth.clear_cookie(req.secure))
    return json_response(dict(ok=True))


def me(req):
    return json_response(dict(user=auth.profile(req.user), auth=auth.auth_enabled()))


def register(router):
    router.add("POST", "/api/auth/login", login, "public")
    router.add("POST", "/api/auth/logout", logout, "public")
    router.add("GET", "/api/auth/me", me)
