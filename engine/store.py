"""قاعدة بيانات المنصة (SQLite): الإعلانات المنشورة، وطلبات الاشتراك، والاشتراكات، وعداد البريد.

الكتابة من لوحة الإدارة وحدها، عدا طلب الاشتراك الذي يرسله الزائر.
على Streamlit Cloud يُمسح القرص عند إعادة النشر، لذلك توجد نسخة احتياطية في لوحة الإدارة.
"""
import hashlib
import secrets
import sqlite3
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path

import config

KINDS = ["وظيفة", "تدريب", "عمل حر", "منحة"]
PLANS = {
    "campus": ("الجامعات والكليات", "فحص برنامج كامل بملف واحد، وتقرير باسم المؤسسة، وإرساله بالبريد"),
    "employer": ("الشركات وجهات التوظيف", "تنشر الإدارة وظائفكم وتدريبكم، وتبرز إعلانكم، وتحلل ملف وظائفكم"),
    "ministry": ("الوزارات والهيئات", "فحص البرامج مثل الجامعات. المؤشرات المجمعة قيد التطوير"),
}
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
"""


def _open(path: Path | None = None) -> sqlite3.Connection:
    path = Path(path or config.APP_DB)
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    db.executescript(_SCHEMA)
    return db


def _write(sql: str, values=()) -> int:
    with closing(_open()) as db, db:
        return db.execute(sql, values).rowcount


def _read(sql: str, values=()) -> list:
    with closing(_open()) as db:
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
    with closing(_open()) as db, db:
        for row in rows:
            title = " ".join(str(row.get("title") or "").split())[:200]
            if not title:
                continue
            text, company, place = (str(row.get(k) or "").strip() for k in ("text", "company", "place"))
            mark = hashlib.sha256("|".join((title, company, place, text[:300])).lower().encode()).hexdigest()
            added += db.execute(
                "INSERT OR IGNORE INTO jobs (title, company, place, kind, text, link, source, job, featured, posted, expires, fingerprint)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (title, company[:150], place[:100], row["kind"] if row.get("kind") in KINDS else guess_kind(title), text[:4000],
                 safe_link(row.get("link")), str(row.get("source") or "")[:80], row.get("job") or None,
                 int(bool(row.get("featured"))), _today(), expires, mark)).rowcount
    return added


def public_jobs() -> list:
    return _read("SELECT * FROM jobs WHERE active=1 AND expires>=? ORDER BY featured DESC, id DESC", (_today(),))


def has_jobs() -> bool:
    """هل يوجد إعلان ظاهر؟ عند أي عطل في القاعدة تبقى صفحة الإعلانات مخفية وتعمل بقية المنصة."""
    try:
        return bool(_read("SELECT 1 FROM jobs WHERE active=1 AND expires>=? LIMIT 1", (_today(),)))
    except sqlite3.Error:
        return False


def all_jobs() -> list:
    return _read("SELECT * FROM jobs ORDER BY id DESC")


def set_job(job_id: int, **changes) -> int:
    allowed = {k: int(v) for k, v in changes.items() if k in ("active", "featured")}
    fields = ", ".join(f"{k}=?" for k in allowed)
    return _write(f"UPDATE jobs SET {fields} WHERE id=?", (*allowed.values(), job_id)) if allowed else 0


def delete_job(job_id: int) -> int:
    return _write("DELETE FROM jobs WHERE id=?", (job_id,))


# ---------- الاشتراكات ----------
def add_request(name: str, institution: str, email: str, plan: str, note: str = "") -> bool:
    if plan not in PLANS or _read("SELECT COUNT(*) n FROM requests")[0]["n"] >= MAX_REQUESTS:
        return False
    return bool(_write("INSERT INTO requests (name, institution, email, plan, note, created) VALUES (?,?,?,?,?,?)",
                       (name.strip()[:120], institution.strip()[:150], email.strip()[:200], plan, note.strip()[:1000], _today())))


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
    except sqlite3.Error:
        return None


def current(sub_id) -> dict | None:
    """يُراجع في كل تحميل للصفحة، فإيقاف الاشتراك يسري فورًا."""
    try:
        return _valid("id=?", sub_id) if isinstance(sub_id, int) else None
    except sqlite3.Error:
        return None


def _valid(where: str, value) -> dict | None:
    found = _read(f"SELECT id, institution, plan, expires FROM subscriptions WHERE {where} AND active=1 AND expires>=?",
                  (value, _today()))
    return found[0] if found else None


# ---------- البريد والنسخ ----------
def mail_allowed(limit: int) -> bool:
    """يحجز رسالة من حصة اليوم. False عند بلوغ الحد."""
    with closing(_open()) as db, db:
        db.execute("INSERT OR IGNORE INTO mail VALUES (?, 0)", (_today(),))
        return bool(db.execute("UPDATE mail SET sent=sent+1 WHERE day=? AND sent<?", (_today(), limit)).rowcount)


def mail_today() -> int:
    rows = _read("SELECT sent FROM mail WHERE day=?", (_today(),))
    return rows[0]["sent"] if rows else 0


def backup() -> bytes:
    with closing(_open()) as db:
        return db.serialize()


def restore(data: bytes) -> None:
    """يستبدل القاعدة بنسخة احتياطية بعد التحقق من سلامتها وجداولها."""
    if not data.startswith(b"SQLite format 3\x00"):
        raise ValueError("الملف ليس نسخة احتياطية صالحة.")
    with closing(sqlite3.connect(":memory:")) as copy:
        try:
            copy.deserialize(data)
            tables = {r[0] for r in copy.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            healthy = copy.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            triggers = copy.execute("SELECT COUNT(*) FROM sqlite_master WHERE type IN ('trigger','view')").fetchone()[0]
        except (sqlite3.Error, OverflowError):
            raise ValueError("الملف ليس نسخة احتياطية صالحة.") from None
        if not healthy or triggers or not {"jobs", "requests", "subscriptions", "mail"} <= tables:
            raise ValueError("الملف ليس نسخة احتياطية من نواة.")
        with closing(_open()) as db:
            copy.backup(db)
