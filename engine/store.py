"""قاعدة بيانات المنصة: الإعلانات المنشورة، وطلبات الاشتراك، والاشتراكات، وعداد البريد.

الكتابة من لوحة الإدارة وحدها، عدا طلب الاشتراك الذي يرسله الزائر.
- مع DATABASE_URL في الأسرار: PostgreSQL خارجية تبقى بعد إعادة التشغيل والنشر.
- بدونها: ملف SQLite محلي يُمسح على Streamlit Cloud عند إعادة النشر.
لا ننتقل من الأولى إلى الثانية عند العطل، حتى لا تتوزع البيانات بين مكانين دون أن ينتبه أحد.
"""
import hashlib
import secrets
import sqlite3
import threading
import time
from contextlib import closing, contextmanager
from datetime import date, timedelta
from pathlib import Path

import config

try:
    import psycopg
    from psycopg_pool import ConnectionPool, PoolTimeout
except ImportError:  # المنصة تعمل بـ SQLite دون المكتبة
    psycopg = None

KINDS = ["وظيفة", "تدريب", "عمل حر", "منحة"]
PLANS = {
    "campus": ("الجامعات والكليات", "فحص برنامج كامل بملف واحد، وتقرير باسم المؤسسة، وإرساله بالبريد"),
    "employer": ("الشركات وجهات التوظيف", "تنشر الإدارة وظائفكم وتدريبكم، وتبرز إعلانكم، وتحلل ملف وظائفكم"),
    "ministry": ("الوزارات والهيئات", "فحص البرامج مثل الجامعات. المؤشرات المجمعة قيد التطوير"),
}
MAX_WAITING = 500  # أقصى إعلانات تنتظر المراجعة، حتى لا تُملأ القاعدة آليًا
MAX_REQUESTS = 5000  # سقف يمنع ملء القاعدة بطلبات آلية

_SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (id INTEGER PRIMARY KEY, title TEXT NOT NULL, company TEXT, place TEXT, kind TEXT, text TEXT,
  link TEXT, source TEXT, job TEXT, featured INTEGER DEFAULT 0, active INTEGER DEFAULT 1, posted TEXT, expires TEXT,
  fingerprint TEXT UNIQUE);
CREATE TABLE IF NOT EXISTS requests (id INTEGER PRIMARY KEY, name TEXT, institution TEXT, email TEXT, plan TEXT, note TEXT,
  created TEXT, done INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS subscriptions (id INTEGER PRIMARY KEY, institution TEXT, plan TEXT, code_hash TEXT UNIQUE,
  starts TEXT, expires TEXT, active INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS mail (day TEXT PRIMARY KEY, sent INTEGER);
CREATE TABLE IF NOT EXISTS feeds (name TEXT PRIMARY KEY, saved DOUBLE PRECISION, body TEXT);
CREATE TABLE IF NOT EXISTS ads (id TEXT PRIMARY KEY, board TEXT, company TEXT, title TEXT, country TEXT, city TEXT, link TEXT, posted TEXT, closes TEXT,
  said TEXT, field TEXT, level TEXT, years INTEGER, skills TEXT, text TEXT, detailed INTEGER DEFAULT 0, first_seen TEXT, last_seen TEXT, closed TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS employers (id INTEGER PRIMARY KEY, name TEXT, email TEXT, website TEXT, code_hash TEXT UNIQUE, email_ok INTEGER DEFAULT 0,
  verified INTEGER DEFAULT 0, plan TEXT DEFAULT 'free', plan_until TEXT DEFAULT '', created TEXT);
CREATE TABLE IF NOT EXISTS posts (id INTEGER PRIMARY KEY, employer_id INTEGER, title TEXT, kind TEXT, country TEXT, city TEXT, text TEXT, link TEXT, closes TEXT,
  field TEXT, level TEXT, skills TEXT, status TEXT DEFAULT 'waiting', reason TEXT DEFAULT '', is_featured INTEGER DEFAULT 0, featured_until TEXT DEFAULT '',
  created TEXT, reviewed TEXT DEFAULT '', fingerprint TEXT UNIQUE, years INTEGER);
CREATE TABLE IF NOT EXISTS post_stats (post_id INTEGER, day TEXT, what TEXT, skill TEXT DEFAULT '', n INTEGER, PRIMARY KEY (post_id, day, what, skill));
"""
_ADDED = (("posts", "years", "INTEGER"), ("employers", "login", "TEXT"), ("employers", "pass", "TEXT"))  # أعمدة أُضيفت بعد إنشاء الجدول: CREATE IF NOT EXISTS لا يضيفها إلى قاعدة قائمة
_INDEX = "CREATE UNIQUE INDEX IF NOT EXISTS employers_login ON employers (login)"  # حساب واحد لكل بريد. الجهات القديمة بلا كلمة مرور قيمتها NULL


TABLES = {
    "jobs": ("id", "title", "company", "place", "kind", "text", "link", "source", "job", "featured", "active", "posted", "expires",
             "fingerprint"),
    "requests": ("id", "name", "institution", "email", "plan", "note", "created", "done"),
    "subscriptions": ("id", "institution", "plan", "code_hash", "starts", "expires", "active"),
    "mail": ("day", "sent"),
    "employers": ("id", "name", "email", "website", "code_hash", "email_ok", "verified", "plan", "plan_until", "created", "login", "pass"),
    "post_stats": ("post_id", "day", "what", "skill", "n"),
    "posts": ("id", "employer_id", "title", "kind", "country", "city", "text", "link", "closes", "field", "level", "skills", "status", "reason", "is_featured", "featured_until", "created", "reviewed", "fingerprint", "years"),
}
OLDER = {"jobs", "requests", "subscriptions", "mail"}  # جداول أول نسخة احتياطية. الأحدث منها يبقى كما هو إن غاب عن الملف
RETRY_AFTER = 20  # ثوانٍ بين محاولات الاتصال بعد عطل، حتى لا ينتظر كل زائر


class StoreDown(RuntimeError):
    """قاعدة البيانات الدائمة لا ترد. الرسالة آمنة للعرض بلا تفاصيل الخادم."""


Error = (sqlite3.Error, StoreDown)
_state = {"url": "", "pool": None, "down_until": 0.0}
_lock = threading.Lock()


def use(url: str) -> None:
    """يحدد القاعدة الدائمة. نص فارغ يعني SQLite المحلية."""
    url = (url or "").strip()
    with _lock:
        if url == _state["url"]:
            return
        old, _state["pool"] = _state["pool"], None
        _state.update(url=url, down_until=0.0)
    if old:
        old.close()


def permanent() -> bool:
    return bool(_state["url"])


def _pool():
    """اتصالات مشتركة بين الزوار، تُنشأ مع الجداول عند أول استخدام."""
    with _lock:
        if _state["pool"] is None:
            if psycopg is None or time.monotonic() < _state["down_until"]:
                raise StoreDown("قاعدة البيانات لا ترد الآن.")
            pool = None
            try:
                info = psycopg.conninfo.conninfo_to_dict(_state["url"])
                if not str(info.get("host", "")).startswith(("localhost", "127.0.0.1", "/")) and \
                        info.get("sslmode") not in ("verify-ca", "verify-full"):
                    info["sslmode"] = "require"  # لا نرسل كلمة المرور بلا تشفير
                # min_size=0 يترك القاعدة المجانية تنام، وprepare_threshold=None يناسب الروابط المجمّعة (pooler)
                pool = ConnectionPool(psycopg.conninfo.make_conninfo(**info), min_size=0, max_size=5, max_idle=120, timeout=10,
                                      check=ConnectionPool.check_connection, open=True,
                                      kwargs={"row_factory": psycopg.rows.dict_row, "prepare_threshold": None, "connect_timeout": 8})
                with pool.connection() as db:
                    db.execute("SELECT pg_advisory_xact_lock(530)")  # نسختان من التطبيق لا تنشئان الجداول معًا
                    db.execute(_SCHEMA.replace("INTEGER PRIMARY KEY", "BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY"))
                    for table, column, kind in _ADDED:
                        db.execute(f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS {column} {kind}")
                    db.execute(_INDEX)
            except (psycopg.Error, PoolTimeout):
                if pool:
                    pool.close()
                _state["down_until"] = time.monotonic() + RETRY_AFTER
                raise StoreDown("قاعدة البيانات لا ترد الآن.") from None
            _state["pool"] = pool
        return _state["pool"]


class _Postgres:
    """نفس واجهة sqlite3 التي يحتاجها هذا الملف."""

    def __init__(self, db):
        self.db = db

    def execute(self, sql: str, values=()):
        clean = tuple(v.replace("\x00", "").encode("utf-8", "ignore").decode() if isinstance(v, str) else v for v in values)
        return self.db.execute(sql.replace("?", "%s"), clean)


@contextmanager
def _db():
    """اتصال واحد في معاملة واحدة: تُحفظ كلها أو لا يُحفظ شيء."""
    if not permanent():
        with closing(_open()) as db, db:
            yield db
        return
    pool = _pool()
    try:
        with pool.connection() as db:
            yield _Postgres(db)
    except PoolTimeout:
        use_again, _state["pool"] = _state["pool"], None
        _state["down_until"] = time.monotonic() + RETRY_AFTER
        if use_again:
            use_again.close()
        raise StoreDown("قاعدة البيانات لا ترد الآن.") from None
    except psycopg.Error:
        raise StoreDown("تعذر تنفيذ العملية على قاعدة البيانات.") from None


def check() -> None:
    """يرفع Error إن كانت القاعدة لا ترد."""
    _read("SELECT 1 AS ok")


def _upgrade(db: sqlite3.Connection) -> None:
    for table, column, kind in _ADDED:
        have = [r[1] for r in db.execute(f"PRAGMA table_info({table})")]
        if have and column not in have:
            try:
                db.execute(f"ALTER TABLE {table} ADD COLUMN {column} {kind}")
            except sqlite3.OperationalError as error:  # زائر آخر سبقنا إليها
                if "duplicate" not in str(error):
                    raise
    if [1 for _ in db.execute("PRAGMA table_info(employers)")]:
        db.execute(_INDEX)


def _open(path: Path | None = None) -> sqlite3.Connection:
    path = Path(path or config.APP_DB)
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    db.executescript(_SCHEMA)
    _upgrade(db)
    return db


def _write(sql: str, values=()) -> int:
    with _db() as db:
        return db.execute(sql, values).rowcount


def _read(sql: str, values=()) -> list:
    with _db() as db:
        return [dict(r) for r in db.execute(sql, values)]


def _today() -> str:
    return date.today().isoformat()


# ---------- الإعلانات ----------
def safe_link(url) -> str:
    url = str(url or "").strip()
    return url if url.startswith(("https://", "http://")) and len(url) < 1000 else ""


def guess_kind(title: str) -> str:
    return "تدريب" if any(w in title.lower() for w in ("متدرب", "تدريب صيفي", "intern ", "internship", "trainee")) else KINDS[0]


def publish(rows: list, days: int = 30) -> int:
    """ينشر الإعلانات الجديدة ويتجاهل المكرر. يعيد عدد ما نُشر."""
    added, expires = 0, (date.today() + timedelta(days=days)).isoformat()
    with _db() as db:
        for row in rows:
            title = " ".join(str(row.get("title") or "").split())[:200]
            if not title:
                continue
            text, company, place = (str(row.get(k) or "").strip() for k in ("text", "company", "place"))
            mark = hashlib.sha256("|".join((title, company, place, text[:300])).lower().encode()).hexdigest()
            added += db.execute(
                "INSERT INTO jobs (title, company, place, kind, text, link, source, job, featured, posted, expires, fingerprint)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT DO NOTHING",
                (title, company[:150], place[:100], row["kind"] if row.get("kind") in KINDS else guess_kind(title), text[:4000],
                 safe_link(row.get("link")), str(row.get("source") or "")[:80], row.get("job") or None,
                 int(bool(row.get("featured"))), _today(), expires, mark)).rowcount
    return added


def public_jobs() -> list:
    try:
        return _read("SELECT * FROM jobs WHERE active=1 AND expires>=? ORDER BY featured DESC, id DESC", (_today(),))
    except Error:  # صفحة الزائر تقول «لا توجد إعلانات الآن» بدل رسالة عطل
        return []


def keep_feed(name: str, body: str) -> None:
    """آخر نسخة سليمة من مصدر وظائف خارجي. بيانات عامة مؤقتة، فلا تدخل النسخة الاحتياطية."""
    with _db() as db:
        db.execute("INSERT INTO feeds (name, saved, body) VALUES (?,?,?) ON CONFLICT (name) DO UPDATE SET saved=excluded.saved, body=excluded.body", (name, time.time(), body))


def feed(name: str) -> tuple:
    rows = _read("SELECT saved, body FROM feeds WHERE name=?", (name,))
    return (rows[0]["saved"], rows[0]["body"]) if rows else (0, "")


_AD = ("id", "board", "company", "title", "country", "city", "link", "posted", "closes", "said", "field", "level", "years", "skills", "text", "detailed")


def keep_ads(rows: list, today: str) -> None:
    """إعلانات المستودع (engine/market.py). المعروف يُحدَّث، وما قرأناه من نصه لا يُمحى بنسخة بلا نص."""
    known = ", ".join(f"{c}=CASE WHEN excluded.detailed>0 THEN excluded.{c} ELSE ads.{c} END" for c in ("level", "years", "skills", "text", "detailed"))
    for start in range(0, len(rows), 50):  # دفعات، فالقاعدة البعيدة بطيئة مع سطر لكل طلب
        part = rows[start:start + 50]
        marks = ",".join("(" + ",".join("?" * (len(_AD) + 2)) + ")" for _ in part)
        _write(f"INSERT INTO ads ({', '.join(_AD)}, first_seen, last_seen) VALUES {marks} ON CONFLICT (id) DO UPDATE SET title=excluded.title, company=excluded.company, city=excluded.city, "
               f"link=excluded.link, posted=excluded.posted, closes=excluded.closes, field=excluded.field, last_seen=excluded.last_seen, closed='', {known}",
               tuple(v for r in part for v in (*(r[c] for c in _AD), today, today)))


def close_ads(board: str, today: str) -> int:
    """إعلان اختفى من صفحة الشركة في آخر قراءة كاملة يُغلق ويبقى للإحصاء."""
    return _write("UPDATE ads SET closed=? WHERE board=? AND last_seen<? AND closed=''", (today, board, today))


def ads_waiting(limit: int, version: int) -> list:
    return _read(f"SELECT {', '.join(_AD)}, closed FROM ads WHERE detailed<>? AND closed='' AND board LIKE ? ORDER BY posted DESC LIMIT ?", (version, "smartrecruiters:%", limit))


def open_ads() -> list:
    return _read(f"SELECT {', '.join(_AD)}, closed FROM ads WHERE closed='' AND (closes='' OR closes>=?) ORDER BY posted DESC, id LIMIT 10000", (_today(),))


def ads_by_week() -> list:
    """إعلانات ظهرت بعد أول يوم جمع، حتى لا يبدو أول أسبوع قفزة في السوق."""
    days = _read("SELECT first_seen AS day, COUNT(*) AS n FROM ads GROUP BY first_seen ORDER BY first_seen")
    out = {}
    for row in days[1:]:
        day = date.fromisoformat(row["day"])
        week = (day - timedelta(days=day.weekday())).isoformat()
        out[week] = out.get(week, 0) + row["n"]
    return sorted(out.items())


def has_jobs() -> bool:
    """هل يوجد إعلان ظاهر؟ عند أي عطل في القاعدة تبقى صفحة الإعلانات مخفية وتعمل بقية المنصة."""
    try:
        return bool(_read("SELECT 1 FROM jobs WHERE active=1 AND expires>=? LIMIT 1", (_today(),)))
    except Error:
        return False


def all_jobs() -> list:
    return _read("SELECT * FROM jobs ORDER BY id DESC")


def set_job(job_id: int, **changes) -> int:
    allowed = {k: int(v) for k, v in changes.items() if k in ("active", "featured")}
    fields = ", ".join(f"{k}=?" for k in allowed)
    return _write(f"UPDATE jobs SET {fields} WHERE id=?", (*allowed.values(), job_id)) if allowed else 0


def delete_job(job_id: int) -> int:
    return _write("DELETE FROM jobs WHERE id=?", (job_id,))


# ---------- أصحاب الأعمال وإعلاناتهم ----------
def _seal(password: str) -> str:
    """بصمة بطيئة بملح عشوائي (scrypt). كلمة المرور نفسها لا تُحفظ في أي مكان."""
    salt = secrets.token_bytes(16)
    return f"{salt.hex()}${hashlib.scrypt(password.encode(), salt=salt, n=2 ** 14, r=8, p=1).hex()}"


def _fits(password: str, sealed: str | None) -> bool:
    salt, _, mark = (sealed or f"{'00' * 16}$").partition("$")  # بلا حساب نحسب أيضًا، فلا يكشف زمن الرد وجود البريد
    made = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2 ** 14, r=8, p=1).hex()
    return bool(mark) and secrets.compare_digest(made, mark)


_login = lambda email: str(email).strip().lower()[:200]
_mark = lambda sealed: hashlib.sha256(sealed.encode()).hexdigest()[:24]
_tries, TRIES, REST = {}, 8, 15 * 60  # محاولات خاطئة لكل بريد، ثم راحة ربع ساعة


def _allowed(login: str) -> bool:
    with _lock:
        now = time.time()
        for old in [k for k, v in _tries.items() if now - v[1] > REST]:
            _tries.pop(old)
        count, since = _tries.get(login, (0, now))
        _tries[login] = (count + 1, since)
        return count < TRIES


def add_employer(name: str, email: str, website: str = "", email_ok: bool = False, password: str = "") -> tuple:
    """(رقم الجهة، كود الاستعادة)، أو (None, "") إن كان للبريد حساب. الكود لا يُحفظ، فقط بصمته."""
    code = secrets.token_hex(10)
    with _db() as db:
        added = db.execute("INSERT INTO employers (name, email, website, code_hash, email_ok, created, login, pass) VALUES (?,?,?,?,?,?,?,?) ON CONFLICT DO NOTHING",
                           (name.strip()[:150], _login(email), safe_link(website), _hash(code), int(email_ok), _today(), _login(email) if password else None, _seal(password) if password else None)).rowcount
        found = [dict(r) for r in db.execute("SELECT id FROM employers WHERE code_hash=?", (_hash(code),))]
    return (found[0]["id"], code) if added and found else (None, "")


def sign_in(email: str, password: str) -> dict | None:
    """تصريح الجلسة {id, mark}، أو None عند أي شك أو عطل أو كثرة محاولات (Fail-Closed)."""
    login = _login(email)
    if not login or not 1 <= len(password) <= 200 or not _allowed(login):
        return None
    try:
        found = _read("SELECT id, pass FROM employers WHERE login=?", (login,))
    except Error:
        return None
    if not _fits(password, found[0]["pass"] if found else None):
        return None
    with _lock:
        _tries.pop(login, None)
    return {"id": found[0]["id"], "mark": _mark(found[0]["pass"])}


def account(session) -> dict | None:
    """صاحب الجلسة. تغيير كلمة المرور أو حذف الحساب يُنهي كل الجلسات الأخرى فورًا."""
    if not isinstance(session, dict):
        return None
    try:
        found = _read("SELECT id, name, email, website, email_ok, verified, plan, plan_until, created, pass FROM employers WHERE id=?", (session.get("id"),))
    except Error:
        return None
    if not found or not found[0]["pass"] or not secrets.compare_digest(_mark(found[0].pop("pass")), str(session.get("mark"))):
        return None
    return found[0]


def reset_password(email: str, code: str, password: str) -> tuple:
    """(تصريح الجلسة، كود استعادة جديد) أو (None, ""). الكود يعمل مرة واحدة ومع بريده فقط."""
    login = _login(email)
    if not login or not password or not 8 <= len(str(code).strip()) <= 64 or not _allowed(login):
        return None, ""
    fresh, sealed = secrets.token_hex(10), _seal(password)
    try:
        with _db() as db:
            taken = [1 for _ in db.execute("SELECT id FROM employers WHERE login=? AND code_hash<>?", (login, _hash(code)))]
            if taken or db.execute("UPDATE employers SET login=?, pass=?, code_hash=? WHERE email=? AND code_hash=?", (login, sealed, _hash(fresh), login, _hash(code))).rowcount != 1:
                return None, ""
            who = [dict(r) for r in db.execute("SELECT id FROM employers WHERE login=?", (login,))][0]["id"]
    except Error:
        return None, ""
    with _lock:
        _tries.pop(login, None)
    return {"id": who, "mark": _mark(sealed)}, fresh


def change_password(employer_id: int, old: str, new: str) -> dict | None:
    found = _read("SELECT login, pass FROM employers WHERE id=?", (employer_id,))
    if not found or not _allowed(found[0]["login"] or "") or not _fits(old, found[0]["pass"]):
        return None
    sealed = _seal(new)
    _write("UPDATE employers SET pass=? WHERE id=?", (sealed, employer_id))
    with _lock:
        _tries.pop(found[0]["login"], None)
    return {"id": employer_id, "mark": _mark(sealed)}


def new_recovery(employer_id: int) -> str:
    """كود استعادة جديد يعطيه المشرف لصاحب الحساب بعد التأكد منه. القديم يتوقف."""
    code = secrets.token_hex(10)
    return code if _write("UPDATE employers SET code_hash=? WHERE id=?", (_hash(code), employer_id)) else ""


def confirm_email(employer_id: int, email: str) -> int:
    return _write("UPDATE employers SET email_ok=1 WHERE id=? AND email=?", (employer_id, _login(email)))


def employers_today() -> int:
    return _read("SELECT COUNT(*) AS n FROM employers WHERE created=?", (_today(),))[0]["n"]


def employer(code) -> dict | None:
    """صاحب الكود، أو None عند أي شك أو عطل (Fail-Closed)."""
    if not isinstance(code, str) or not 8 <= len(code.strip()) <= 64:
        return None
    try:
        found = _read("SELECT id, name, email, website, email_ok, verified, plan, plan_until FROM employers WHERE code_hash=?", (_hash(code),))
        return found[0] if found else None
    except Error:
        return None


_POST = ("title", "kind", "country", "city", "text", "link", "closes", "field", "level", "skills", "years")


def _print(employer_id: int, post: dict) -> str:
    return hashlib.sha256("|".join((str(employer_id), *(str(post[k]) for k in ("title", "country", "city", "closes")), post["text"][:300])).lower().encode()).hexdigest()


def add_post(employer_id: int, post: dict, publish: bool = False) -> str:
    """'ok' أو 'same' للمكرر أو 'full' عند امتلاء قائمة المراجعة. publish للشركة الموثّقة وحدها، وغيرها ينتظر المشرف."""
    with _db() as db:
        if not publish and [dict(r) for r in db.execute("SELECT COUNT(*) AS n FROM posts WHERE status='waiting'")][0]["n"] >= MAX_WAITING:
            return "full"
        added = db.execute(f"INSERT INTO posts (employer_id, {', '.join(_POST)}, created, reviewed, status, fingerprint) VALUES ({','.join('?' * (len(_POST) + 5))}) ON CONFLICT DO NOTHING",
                           (employer_id, *(post[k] for k in _POST), _today(), _today() if publish else "", "live" if publish else "waiting", _print(employer_id, post))).rowcount
    return "ok" if added else "same"


def edit_post(post_id: int, employer_id: int, post: dict, publish: bool = False) -> str:
    """'ok' أو 'same' أو 'gone'. المنشور يبقى منشورًا للشركة الموثّقة فقط. المرفوض يعود دائمًا إلى المراجعة."""
    mark = _print(employer_id, post)
    with _db() as db:
        if [1 for _ in db.execute("SELECT id FROM posts WHERE fingerprint=? AND id<>?", (mark, post_id))]:
            return "same"
        done = db.execute(f"UPDATE posts SET {', '.join(f'{k}=?' for k in _POST)}, fingerprint=?, reason='', status=CASE WHEN ?=1 AND status IN ('live','paused') THEN 'live' ELSE 'waiting' END "
                          "WHERE id=? AND employer_id=? AND status IN ('waiting','live','paused','rejected')", (*(post[k] for k in _POST), mark, int(publish), post_id, employer_id)).rowcount
    return "ok" if done else "gone"


def pause_post(post_id: int, employer_id: int, pause: bool) -> int:
    """إيقاف مؤقت أو عودة. العودة لما سبق نشره فقط."""
    return _write("UPDATE posts SET status=? WHERE id=? AND employer_id=? AND status=?", ("paused" if pause else "live", post_id, employer_id, "live" if pause else "paused"))


def renew_post(post_id: int, employer_id: int, closes: str, most: int = 90) -> int:
    """يمد موعد إعلان سبق نشره، ولو انتهى."""
    if not _today() < closes <= (date.fromisoformat(_today()) + timedelta(days=most)).isoformat():
        return 0
    return _write("UPDATE posts SET closes=? WHERE id=? AND employer_id=? AND status IN ('live','paused')", (closes, post_id, employer_id))


def track(rows: list) -> None:
    """يزيد عدادات الإعلانات: (رقم الإعلان، الحدث، المهارة). أرقام مجمعة باليوم، بلا أي بيان عن الزائر. لا يوقف الصفحة عند العطل."""
    try:
        with _db() as db:
            for post_id, what, skill in sorted(rows):
                db.execute("INSERT INTO post_stats (post_id, day, what, skill, n) SELECT id, ?, ?, ?, 1 FROM posts WHERE id=? AND status='live' "
                           "ON CONFLICT (post_id, day, what, skill) DO UPDATE SET n=post_stats.n+1", (_today(), what, skill, post_id))
    except Error:
        pass


def performance(employer_id: int) -> dict:
    """{رقم الإعلان: {seen, open, apply, fit, have: {مهارة: عدد}, lack: {…}}} لإعلانات هذه الجهة وحدها."""
    out = {}
    for r in _read("SELECT s.post_id, s.what, s.skill, SUM(s.n) AS n FROM post_stats s JOIN posts p ON p.id=s.post_id WHERE p.employer_id=? GROUP BY s.post_id, s.what, s.skill", (employer_id,)):
        mine = out.setdefault(r["post_id"], {"seen": 0, "open": 0, "apply": 0, "fit": 0, "have": {}, "lack": {}})
        if r["skill"]:
            mine[r["what"]][r["skill"]] = int(r["n"])
        else:
            mine[r["what"]] = int(r["n"])
    return out


_JOINED = "SELECT p.*, e.name AS company, e.email, e.website, e.email_ok, e.verified, e.plan FROM posts p JOIN employers e ON e.id=p.employer_id"


def posts(status: str) -> list:
    return _read(f"{_JOINED} WHERE p.status=? ORDER BY p.id DESC LIMIT 500", (status,))


def public_posts() -> list:
    """المنشور الساري وحده. لا يخرج منه بريد الجهة. المميز أولًا ما دامت مدة تمييزه سارية."""
    try:
        rows = _read(f"{_JOINED} WHERE p.status='live' AND p.closes>=? ORDER BY p.id DESC LIMIT 2000", (_today(),))
    except Error:
        return []
    for r in rows:
        r["star"] = bool(r["is_featured"]) and r["featured_until"] >= _today()
        for private in ("email", "email_ok", "plan", "reason", "fingerprint"):
            r.pop(private)
    return sorted(rows, key=lambda r: not r["star"])


def employer_posts(employer_id: int) -> list:
    return _read(f"SELECT id, {', '.join(_POST)}, status, reason, created, is_featured, featured_until FROM posts WHERE employer_id=? ORDER BY id DESC LIMIT 200", (employer_id,))


def review_post(post_id: int, live: bool, reason: str = "", featured_until: str = "") -> int:
    """قرار المشرف. التمييز له تاريخ انتهاء دائمًا، فلا يبقى إعلان مثبتًا بعد مدته."""
    return _write("UPDATE posts SET status=?, reason=?, is_featured=?, featured_until=?, reviewed=? WHERE id=?",
                  ("live" if live else "rejected", reason.strip()[:300], int(live and bool(featured_until)), featured_until if live else "", _today(), post_id))


def withdraw_post(post_id: int, employer_id: int) -> int:
    """صاحب الإعلان يسحب إعلانه هو فقط."""
    return _write("UPDATE posts SET status='withdrawn' WHERE id=? AND employer_id=? AND status IN ('waiting','live','paused')", (post_id, employer_id))


def verify_employer(employer_id: int, verified: bool) -> int:
    return _write("UPDATE employers SET verified=? WHERE id=?", (int(verified), employer_id))


def employers() -> list:
    return _read("SELECT id, name, email, website, email_ok, verified, created, login FROM employers ORDER BY verified, id DESC LIMIT 1000")


def delete_employer(employer_id: int) -> int:
    """يحذف الجهة وبياناتها وإعلاناتها، عند طلب صاحبها."""
    with _db() as db:
        db.execute("DELETE FROM post_stats WHERE post_id IN (SELECT id FROM posts WHERE employer_id=?)", (employer_id,))
        db.execute("DELETE FROM posts WHERE employer_id=?", (employer_id,))
        return db.execute("DELETE FROM employers WHERE id=?", (employer_id,)).rowcount


# ---------- الاشتراكات ----------
def add_request(name: str, institution: str, email: str, plan: str, note: str = "") -> bool:
    try:
        if plan not in PLANS or _read("SELECT COUNT(*) AS n FROM requests")[0]["n"] >= MAX_REQUESTS:
            return False
        return bool(_write("INSERT INTO requests (name, institution, email, plan, note, created) VALUES (?,?,?,?,?,?)",
                           (name.strip()[:120], institution.strip()[:150], email.strip()[:200], plan, note.strip()[:1000], _today())))
    except Error:
        return False


def requests() -> list:
    return _read("SELECT * FROM requests ORDER BY done, id DESC")


def close_request(request_id: int) -> int:
    return _write("UPDATE requests SET done=1 WHERE id=?", (request_id,))


def delete_request(request_id: int) -> int:
    return _write("DELETE FROM requests WHERE id=?", (request_id,))


def _hash(code: str) -> str:
    return hashlib.sha256(code.strip().encode()).hexdigest()


def subscribe(institution: str, plan: str, months: int) -> str:
    """ينشئ اشتراكًا ويعيد كود الدخول. الكود لا يُحفظ، فقط بصمته، فلا يمكن عرضه مرة أخرى."""
    if plan not in PLANS or not institution.strip():
        raise ValueError("بيانات الاشتراك ناقصة")
    code = secrets.token_urlsafe(12)
    _write("INSERT INTO subscriptions (institution, plan, code_hash, starts, expires) VALUES (?,?,?,?,?)",
           (institution.strip()[:150], plan, _hash(code), _today(), (date.today() + timedelta(days=round(365.25 * months / 12))).isoformat()))
    return code


def subscriptions() -> list:
    return _read("SELECT id, institution, plan, starts, expires, active FROM subscriptions ORDER BY id DESC")


def set_subscription(sub_id: int, active: bool) -> int:
    return _write("UPDATE subscriptions SET active=? WHERE id=?", (int(active), sub_id))


def check_code(code) -> dict | None:
    """الاشتراك الساري لهذا الكود، أو None عند أي شك أو عطل (Fail-Closed)."""
    if not isinstance(code, str) or not 8 <= len(code.strip()) <= 64:
        return None
    try:
        return _valid("code_hash=?", _hash(code))
    except Error:
        return None


def current(sub_id) -> dict | None:
    """يُراجع في كل تحميل للصفحة، فإيقاف الاشتراك يسري فورًا."""
    try:
        return _valid("id=?", sub_id) if isinstance(sub_id, int) else None
    except Error:
        return None


def _valid(where: str, value) -> dict | None:
    found = _read(f"SELECT id, institution, plan, expires FROM subscriptions WHERE {where} AND active=1 AND expires>=?",
                  (value, _today()))
    return found[0] if found else None


# ---------- البريد والنسخ ----------
def mail_allowed(limit: int) -> bool:
    """يحجز رسالة من حصة اليوم. False عند بلوغ الحد أو تعطل القاعدة."""
    try:
        with _db() as db:
            db.execute("INSERT INTO mail (day, sent) VALUES (?, 0) ON CONFLICT DO NOTHING", (_today(),))
            return bool(db.execute("UPDATE mail SET sent=sent+1 WHERE day=? AND sent<?", (_today(), limit)).rowcount)
    except Error:
        return False


def mail_today() -> int:
    rows = _read("SELECT sent FROM mail WHERE day=?", (_today(),))
    return rows[0]["sent"] if rows else 0


def _rows(db, tables=None) -> dict:
    return {t: [tuple(dict(r)[c] for c in columns) for r in db.execute(f"SELECT {', '.join(columns)} FROM {t} ORDER BY 1")]
            for t, columns in TABLES.items() if tables is None or t in tables}


def _fill(db, table: str, rows: list) -> None:
    columns = TABLES[table]
    for row in rows:
        db.execute(f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({','.join('?' * len(columns))})", row)


def backup() -> bytes:
    """ملف SQLite واحد مهما كانت القاعدة، فتنتقل البيانات بينهما بالنسخ والاسترجاع."""
    if not permanent():
        with closing(_open()) as db:
            return db.serialize()
    with _db() as db:
        db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")  # لقطة واحدة متسقة للجداول كلها
        data = _rows(db)
    with closing(sqlite3.connect(":memory:")) as copy:
        copy.executescript(_SCHEMA)
        _upgrade(copy)
        for table, rows in data.items():
            _fill(copy, table, rows)
        copy.commit()
        return copy.serialize()


def restore(data: bytes) -> None:
    """يستبدل القاعدة بنسخة احتياطية بعد التحقق من سلامتها وجداولها."""
    if not data.startswith(b"SQLite format 3\x00"):
        raise ValueError("الملف ليس نسخة احتياطية صالحة.")
    with closing(sqlite3.connect(":memory:")) as copy:
        copy.row_factory = sqlite3.Row
        try:
            copy.deserialize(data)
            tables = {r[0] for r in copy.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            healthy = copy.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            triggers = copy.execute("SELECT COUNT(*) FROM sqlite_master WHERE type IN ('trigger','view')").fetchone()[0]
        except (sqlite3.Error, OverflowError):
            raise ValueError("الملف ليس نسخة احتياطية صالحة.") from None
        if not healthy or triggers or not OLDER <= tables:
            raise ValueError("الملف ليس نسخة احتياطية من نواة.")
        _upgrade(copy)
        if not permanent():
            missing = [t for t in TABLES if t not in tables]
            with closing(_open()) as db:
                kept = _rows(db, missing)  # جداول أحدث من الملف: نبقيها كما هي
                copy.backup(db)
                db.executescript(_SCHEMA)
                _upgrade(db)
                with db:
                    for table, values in kept.items():
                        _fill(db, table, values)
            return
        try:
            rows = _rows(copy, tables)
        except sqlite3.Error:
            raise ValueError("الملف ليس نسخة احتياطية من نواة.") from None
    check()  # نفرق بين قاعدة لا ترد وملف لا يصلح
    try:
        with _db() as db:  # معاملة واحدة: عند أي خطأ تبقى البيانات القديمة كما هي
            for table, values in rows.items():
                db.execute(f"DELETE FROM {table}")
                _fill(db, table, values)
                if "id" in TABLES[table]:  # الترقيم يكمل بعد آخر صف مسترجع
                    db.execute(f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), (SELECT COALESCE(MAX(id), 0) + 1 FROM {table}), false)")
    except StoreDown:
        raise ValueError("تعذر استرجاع الملف، وبقيت البيانات الحالية كما هي.") from None
