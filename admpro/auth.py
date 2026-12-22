"""Mã đăng nhập, phiên làm việc (cookie ký HMAC), chống dò mã.

* Mã là chuỗi ngẫu nhiên 10 ký tự (≈50 bit), không phân biệt hoa/thường, bỏ qua dấu gạch/khoảng trắng.
* CSDL chỉ lưu HMAC-SHA256(secret, mã) — không lưu mã gốc. Mã chỉ hiện đúng một lần khi tạo/đặt lại.
* Phiên là cookie HttpOnly chứa {user_id, hạn, dấu vân tay mã} ký HMAC; đặt lại mã hoặc khoá tài khoản
  làm phiên cũ mất hiệu lực ngay (mỗi yêu cầu đều tra lại người dùng).
"""
import base64
import hashlib
import hmac
import json
import logging
import os
import secrets
import time

from . import store as _store

log = logging.getLogger("admpro.auth")

COOKIE = "admpro_session"
ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"      # bỏ I, O, 0, 1 dễ nhầm
SESSION_HOURS = float(os.environ.get("ADMPRO_SESSION_HOURS", 12))
MAX_FAILS = int(os.environ.get("ADMPRO_MAX_FAILS", 8))          # số lần sai tối đa trong cửa sổ
FAIL_WINDOW_MIN = int(os.environ.get("ADMPRO_FAIL_WINDOW_MIN", 10))
MIN_ADMIN_CODE = 12


def is_production():
    return os.environ.get("ADMPRO_ENV", "").lower() == "production" or bool(os.environ.get("VERCEL"))


def auth_enabled():
    return os.environ.get("ADMPRO_AUTH", "on").lower() not in ("off", "0", "false", "no")


# ---- mã ------------------------------------------------------------------
def normalize(code):
    return "".join(ch for ch in (code or "") if ch.isalnum()).upper()


def generate_code():
    raw = "".join(secrets.choice(ALPHABET) for _ in range(10))
    return f"{raw[:5]}-{raw[5:]}"


def hint(code):
    n = normalize(code)
    return "…" + n[-3:]


def secret():
    env = os.environ.get("ADMPRO_SECRET", "").strip()
    if env:
        return env.encode()
    if is_production():
        raise _store.ConfigError("Thiếu biến môi trường ADMPRO_SECRET (chuỗi ngẫu nhiên dài) trên môi trường production.")
    st = _store.get()           # môi trường phát triển: tự sinh và lưu trong CSDL để các worker dùng chung
    val = st.get_meta("secret") or st.set_meta_if_absent("secret", secrets.token_hex(32))
    return val.encode()


def hash_code(code):
    return hmac.new(secret(), normalize(code).encode(), hashlib.sha256).hexdigest()


# ---- phiên -----------------------------------------------------------------
def _b64(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _unb64(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def make_token(user, hours=None):
    payload = json.dumps({"u": user["id"], "e": int(time.time() + 3600 * (hours or SESSION_HOURS)),
                          "f": user["code_hash"][:12]}, separators=(",", ":")).encode()
    p = _b64(payload)
    return p + "." + _b64(hmac.new(secret(), p.encode(), hashlib.sha256).digest())


def read_token(token):
    try:
        p, sig = token.split(".", 1)
        good = _b64(hmac.new(secret(), p.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(sig, good):
            return None
        data = json.loads(_unb64(p))
        return data if data["e"] > time.time() else None
    except (ValueError, KeyError, TypeError):
        return None


def usable(user):
    """Tài khoản còn dùng được: đang bật và chưa hết hạn."""
    if not user or not user["active"]:
        return False
    return not (user["expires_at"] and user["expires_at"] <= _store.now())


def current_user(req):
    """Người dùng của yêu cầu (hoặc None). Tra CSDL mỗi lần để khoá/đặt lại mã có hiệu lực ngay."""
    if not auth_enabled():
        return LOCAL_USER
    tok = req.cookies.get(COOKIE)
    data = read_token(tok) if tok else None
    if not data:
        return None
    user = _store.get().user_by_id(data["u"])
    if not usable(user) or user["code_hash"][:12] != data["f"]:
        return None
    return user


LOCAL_USER = dict(id=0, name="Cục bộ (tắt đăng nhập)", mssv="", class_name="", stt=None, role="admin",
                  active=1, expires_at=None, code_hash="", source="local")


def session_cookie(token, secure, hours=None):
    flags = f"{COOKIE}={token}; Path=/; HttpOnly; SameSite=Lax; Max-Age={int(3600 * (hours or SESSION_HOURS))}"
    return flags + ("; Secure" if secure else "")


def clear_cookie(secure):
    return f"{COOKIE}=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0" + ("; Secure" if secure else "")


def profile(user):
    return dict(id=user["id"], name=user["name"], mssv=user["mssv"], class_name=user["class_name"],
                stt=user["stt"], role=user["role"], expires_at=user["expires_at"])


# ---- khởi tạo quản trị viên ---------------------------------------------------
def bootstrap():
    """Đảm bảo có tài khoản quản trị. Trả về mã tạm (chỉ khi vừa tự sinh ở môi trường phát triển) hoặc None.

    * ADMPRO_ADMIN_CODE đặt → tài khoản “Quản trị” (source=env) luôn đồng bộ với mã đó.
    * Không đặt và chưa có admin → môi trường phát triển tự sinh mã và in ra log một lần.
    """
    st = _store.get()
    env_code = os.environ.get("ADMPRO_ADMIN_CODE", "").strip()
    if env_code:
        if len(normalize(env_code)) < MIN_ADMIN_CODE:
            raise _store.ConfigError(f"ADMPRO_ADMIN_CODE phải có ít nhất {MIN_ADMIN_CODE} ký tự chữ/số.")
        h = hash_code(env_code)
        row = st.env_admin()
        if row is None:
            clash = st.user_by_hash(h)
            if clash is None:
                st.create_user(code_hash=h, code_hint=hint(env_code), name="Quản trị", role="admin", source="env")
        elif row["code_hash"] != h:
            st.set_code(row["id"], h, hint(env_code))
        return None
    if not st.any_admin() and not is_production():
        code = generate_code()
        st.create_user(code_hash=hash_code(code), code_hint=hint(code), name="Quản trị", role="admin", source="env")
        log.warning("Chưa đặt ADMPRO_ADMIN_CODE — đã tạo tài khoản quản trị tạm. MÃ ĐĂNG NHẬP QUẢN TRỊ: %s", code)
        print(f"\n  >>> Mã đăng nhập quản trị (tạm, chỉ hiện một lần): {code}\n", flush=True)
        return code
    return None


_boot_done = False


def ensure_bootstrap():
    """Chạy bootstrap một lần mỗi tiến trình (an toàn khi nhiều tiến trình chạy song song)."""
    global _boot_done
    if not _boot_done:
        bootstrap()
        _boot_done = True


def reset_bootstrap():
    global _boot_done
    _boot_done = False
