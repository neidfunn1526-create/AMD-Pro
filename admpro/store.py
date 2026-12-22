"""Kho dữ liệu người dùng / nhật ký.

* Mặc định dùng SQLite (một tệp, hợp với máy cá nhân và Docker có volume).
* Đặt ``DATABASE_URL=postgres://...`` để dùng Postgres (cần cho Vercel vì hệ tệp serverless không bền).

Cả hai dùng chung một bộ câu lệnh SQL chuẩn: thời gian là chuỗi ISO-8601 UTC, cờ là 0/1.
"""
import contextlib
import datetime as dt
import os
import sqlite3
import threading

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SCHEMA = [
    """CREATE TABLE IF NOT EXISTS users (
        id {pk},
        code_hash TEXT NOT NULL UNIQUE,
        code_hint TEXT NOT NULL DEFAULT '',
        name TEXT NOT NULL,
        mssv TEXT NOT NULL DEFAULT '',
        class_name TEXT NOT NULL DEFAULT '',
        stt INTEGER,
        role TEXT NOT NULL DEFAULT 'student',
        source TEXT NOT NULL DEFAULT 'admin',
        active INTEGER NOT NULL DEFAULT 1,
        note TEXT NOT NULL DEFAULT '',
        expires_at TEXT,
        created_at TEXT NOT NULL,
        last_login_at TEXT,
        login_count INTEGER NOT NULL DEFAULT 0,
        docx_count INTEGER NOT NULL DEFAULT 0
    )""",
    """CREATE TABLE IF NOT EXISTS events (
        id {pk},
        ts TEXT NOT NULL,
        user_id INTEGER,
        kind TEXT NOT NULL,
        detail TEXT NOT NULL DEFAULT '',
        ip TEXT NOT NULL DEFAULT ''
    )""",
    "CREATE INDEX IF NOT EXISTS idx_events_ts ON events (ts)",
    """CREATE TABLE IF NOT EXISTS login_attempts (
        id {pk},
        ts TEXT NOT NULL,
        ip TEXT NOT NULL
    )""",
    "CREATE INDEX IF NOT EXISTS idx_attempts_ip_ts ON login_attempts (ip, ts)",
    "CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT NOT NULL)",
]

USER_FIELDS = ("name", "mssv", "class_name", "stt", "role", "active", "note", "expires_at")


class ConfigError(Exception):
    """Cấu hình cơ sở dữ liệu thiếu/sai (báo cho quản trị viên, không phải lỗi người dùng)."""


def now():
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def ago(**kw):
    return (dt.datetime.now(dt.timezone.utc) - dt.timedelta(**kw)).strftime("%Y-%m-%dT%H:%M:%SZ")


def is_vercel():
    return bool(os.environ.get("VERCEL"))


def adapt_sql(sql, dialect):
    """Đổi dấu ? (kiểu SQLite) sang %s (kiểu psycopg)."""
    return sql.replace("?", "%s") if dialect == "postgres" else sql


class Store:
    def __init__(self, url=None):
        url = url or os.environ.get("DATABASE_URL", "")
        if url.startswith(("postgres://", "postgresql://")):
            self.dialect, self.url = "postgres", url
        else:
            self.dialect = "sqlite"
            path = url[len("sqlite:///"):] if url.startswith("sqlite:///") else (
                os.environ.get("ADMPRO_DB") or os.path.join(ROOT, "instance", "admpro.db"))
            if is_vercel() and not os.environ.get("ADMPRO_DB"):
                raise ConfigError("Vercel không có ổ đĩa bền: hãy đặt biến môi trường DATABASE_URL trỏ tới Postgres "
                                  "(ví dụ Neon trong Vercel Marketplace).")
            self.url = path
            os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        self._init_lock = threading.Lock()
        self._ready = False

    # ---- kết nối ----------------------------------------------------------
    @contextlib.contextmanager
    def conn(self):
        if self.dialect == "postgres":
            try:
                import psycopg
                from psycopg.rows import dict_row
            except ImportError as e:      # pragma: no cover
                raise ConfigError("Thiếu thư viện psycopg: pip install 'psycopg[binary]'") from e
            c = psycopg.connect(self.url, row_factory=dict_row, connect_timeout=10)
        else:
            c = sqlite3.connect(self.url, timeout=15)
            c.row_factory = sqlite3.Row
            c.execute("PRAGMA journal_mode=WAL")
        try:
            yield c
            c.commit()
        except Exception:
            c.rollback()
            raise
        finally:
            c.close()

    def _ensure(self):
        if self._ready:
            return
        with self._init_lock:
            if self._ready:
                return
            pk = "BIGSERIAL PRIMARY KEY" if self.dialect == "postgres" else "INTEGER PRIMARY KEY AUTOINCREMENT"
            with self.conn() as c:
                cur = c.cursor()
                for ddl in SCHEMA:
                    cur.execute(ddl.format(pk=pk))
            self._ready = True

    def _run(self, sql, params=(), fetch="all"):
        self._ensure()
        sql = adapt_sql(sql, self.dialect)
        with self.conn() as c:
            cur = c.cursor()
            cur.execute(sql, params)
            if fetch == "none":
                return None
            rows = cur.fetchall() if fetch == "all" else cur.fetchone()
            if fetch == "all":
                return [dict(r) for r in rows]
            return dict(rows) if rows else None

    def all(self, sql, params=()):
        return self._run(sql, params, "all")

    def one(self, sql, params=()):
        return self._run(sql, params, "one")

    def exec(self, sql, params=()):
        self._run(sql, params, "none")

    # ---- meta (khoá bí mật tự sinh khi không đặt ADMPRO_SECRET) -------------
    def get_meta(self, k):
        r = self.one("SELECT v FROM meta WHERE k = ?", (k,))
        return r["v"] if r else None

    def set_meta_if_absent(self, k, v):
        with contextlib.suppress(Exception):
            self.exec("INSERT INTO meta (k, v) VALUES (?, ?)", (k, v))
        return self.get_meta(k)

    # ---- người dùng ---------------------------------------------------------
    def create_user(self, *, code_hash, code_hint, name, mssv="", class_name="", stt=None, role="student",
                    source="admin", note="", expires_at=None):
        r = self.one(
            "INSERT INTO users (code_hash, code_hint, name, mssv, class_name, stt, role, source, note, expires_at, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) RETURNING id",
            (code_hash, code_hint, name, mssv, class_name, stt, role, source, note, expires_at, now()))
        return r["id"]

    def user_by_id(self, uid):
        return self.one("SELECT * FROM users WHERE id = ?", (uid,))

    def user_by_hash(self, code_hash):
        return self.one("SELECT * FROM users WHERE code_hash = ?", (code_hash,))

    def list_users(self, q="", role="", status=""):
        sql, args = "SELECT * FROM users WHERE 1=1", []
        if q:
            like = f"%{q.lower()}%"
            sql += " AND (LOWER(name) LIKE ? OR LOWER(mssv) LIKE ? OR LOWER(class_name) LIKE ?)"
            args += [like, like, like]
        if role in ("admin", "student"):
            sql += " AND role = ?"
            args.append(role)
        if status == "active":
            sql += " AND active = 1 AND (expires_at IS NULL OR expires_at > ?)"
            args.append(now())
        elif status == "disabled":
            sql += " AND active = 0"
        elif status == "expired":
            sql += " AND expires_at IS NOT NULL AND expires_at <= ?"
            args.append(now())
        return self.all(sql + " ORDER BY role, class_name, stt, name, id", tuple(args))

    def update_user(self, uid, fields):
        keys = [k for k in fields if k in USER_FIELDS]
        if not keys:
            return
        sets = ", ".join(f"{k} = ?" for k in keys)
        self.exec(f"UPDATE users SET {sets} WHERE id = ?", tuple(fields[k] for k in keys) + (uid,))

    def set_code(self, uid, code_hash, code_hint):
        self.exec("UPDATE users SET code_hash = ?, code_hint = ? WHERE id = ?", (code_hash, code_hint, uid))

    def delete_user(self, uid):
        self.exec("DELETE FROM users WHERE id = ?", (uid,))

    def touch_login(self, uid):
        self.exec("UPDATE users SET last_login_at = ?, login_count = login_count + 1 WHERE id = ?", (now(), uid))

    def bump_docx(self, uid):
        self.exec("UPDATE users SET docx_count = docx_count + 1 WHERE id = ?", (uid,))

    def count_active_admins(self):
        r = self.one("SELECT COUNT(*) AS n FROM users WHERE role = 'admin' AND active = 1")
        return r["n"]

    def any_admin(self):
        return self.one("SELECT id FROM users WHERE role = 'admin' LIMIT 1") is not None

    def env_admin(self):
        return self.one("SELECT * FROM users WHERE source = 'env' ORDER BY id LIMIT 1")

    # ---- nhật ký & chống dò mã -----------------------------------------------
    def log(self, kind, user_id=None, detail="", ip=""):
        self.exec("INSERT INTO events (ts, user_id, kind, detail, ip) VALUES (?, ?, ?, ?, ?)",
                  (now(), user_id, kind, detail[:300], ip[:64]))

    def events(self, limit=100, user_id=None, kind=""):
        sql = ("SELECT e.id, e.ts, e.user_id, e.kind, e.detail, e.ip, u.name AS user_name FROM events e "
               "LEFT JOIN users u ON u.id = e.user_id WHERE 1=1")
        args = []
        if user_id:
            sql += " AND e.user_id = ?"
            args.append(user_id)
        if kind:
            sql += " AND e.kind = ?"
            args.append(kind)
        return self.all(sql + " ORDER BY e.id DESC LIMIT ?", tuple(args) + (int(limit),))

    def add_attempt(self, ip):
        self.exec("INSERT INTO login_attempts (ts, ip) VALUES (?, ?)", (now(), ip))

    def recent_attempts(self, ip, since):
        return self.one("SELECT COUNT(*) AS n FROM login_attempts WHERE ip = ? AND ts > ?", (ip, since))["n"]

    def clear_attempts(self, ip):
        self.exec("DELETE FROM login_attempts WHERE ip = ?", (ip,))

    def purge_old(self):
        self.exec("DELETE FROM login_attempts WHERE ts < ?", (ago(days=1),))

    def stats(self):
        n = lambda sql, a=(): self.one(sql, a)["n"]   # noqa: E731
        d1, d7 = ago(days=1), ago(days=7)
        daily = self.all("SELECT substr(ts, 1, 10) AS d, COUNT(*) AS n FROM events WHERE kind = 'login' AND ts > ? "
                         "GROUP BY substr(ts, 1, 10) ORDER BY d", (ago(days=14),))
        return dict(
            users=n("SELECT COUNT(*) AS n FROM users WHERE role = 'student'"),
            admins=n("SELECT COUNT(*) AS n FROM users WHERE role = 'admin'"),
            active=n("SELECT COUNT(*) AS n FROM users WHERE active = 1 AND (expires_at IS NULL OR expires_at > ?)", (now(),)),
            never_logged=n("SELECT COUNT(*) AS n FROM users WHERE role = 'student' AND last_login_at IS NULL"),
            logins_24h=n("SELECT COUNT(*) AS n FROM events WHERE kind = 'login' AND ts > ?", (d1,)),
            active_7d=n("SELECT COUNT(*) AS n FROM users WHERE last_login_at > ?", (d7,)),
            failed_24h=n("SELECT COUNT(*) AS n FROM events WHERE kind = 'login_fail' AND ts > ?", (d1,)),
            docx_total=n("SELECT COALESCE(SUM(docx_count), 0) AS n FROM users"),
            logins_daily=daily,
        )


_store = None
_store_key = None
_lock = threading.Lock()


def get():
    """Singleton theo cấu hình hiện tại (đổi biến môi trường trong test thì tự tạo lại)."""
    global _store, _store_key
    key = (os.environ.get("DATABASE_URL", ""), os.environ.get("ADMPRO_DB", ""))
    with _lock:
        if _store is None or key != _store_key:
            _store, _store_key = Store(), key
        return _store


def reset():
    global _store, _store_key
    with _lock:
        _store = _store_key = None

