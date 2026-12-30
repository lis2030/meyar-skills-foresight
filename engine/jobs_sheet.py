"""قراءة شيتات الوظائف (CSV وExcel) بأي أسماء أعمدة شائعة، وتحليلها وتوقعها. لا شيء يُحفظ على الخادم."""
import zipfile
from io import BytesIO, StringIO

import pandas as pd

import config
from engine.common import normalize_ar
from engine.future import JOBS, match_job
from engine.thesaurus_search import redact_contacts

MAX_ROWS = 20_000
MAX_COLUMNS = 60
MAX_UNZIPPED = 150 * 1024 * 1024  # يمنع ملفات Excel المضغوطة التي تتضخم عند الفتح
MIN_YEARS = 5

COLUMN_NAMES = {
    "title": ["title", "job title", "job", "position", "occupation", "المسمى", "المسمى الوظيفي", "الوظيفة", "اسم الوظيفة",
              "مسمى الوظيفة", "المهنة"],
    "text": ["text", "description", "job description", "requirements", "skills", "الوصف", "نص الإعلان", "المتطلبات",
             "وصف الوظيفة", "المهارات", "التفاصيل"],
    "year": ["year", "date", "posted", "posting date", "السنة", "التاريخ", "تاريخ النشر", "تاريخ الإعلان", "العام"],
    "company": ["company", "employer", "الشركة", "الجهة", "المؤسسة", "صاحب العمل"],
    "link": ["link", "url", "apply", "الرابط", "رابط التقديم"],
    "country": ["country", "location", "city", "الدولة", "المدينة", "المحافظة", "الموقع", "البلد"],
}


class SheetError(ValueError):
    """رسالة عربية آمنة للعرض."""


def read_sheet(name: str, data: bytes) -> pd.DataFrame:
    if len(data) > config.MAX_UPLOAD_MB * 1024 * 1024:
        raise SheetError(f"الملف أكبر من {config.MAX_UPLOAD_MB} ميجابايت.")
    try:
        if name.lower().endswith(".xlsx"):
            with zipfile.ZipFile(BytesIO(data)) as archive:
                if sum(i.file_size for i in archive.infolist()) > MAX_UNZIPPED:
                    raise SheetError("محتوى ملف Excel كبير جدًا بعد فك الضغط.")
            frame = pd.read_excel(BytesIO(data), nrows=MAX_ROWS)
        else:
            frame = _read_csv(data)
    except SheetError:
        raise
    except Exception:  # الملف من المستخدم، وأنواع الأعطال في مكتبات القراءة كثيرة
        raise SheetError("تعذرت قراءة الملف. احفظه بصيغة xlsx أو CSV (UTF-8) وجرّب مرة أخرى.") from None
    frame = frame.iloc[:, :MAX_COLUMNS].dropna(how="all").reset_index(drop=True)
    frame.columns = [str(c).strip() for c in frame.columns]
    if frame.empty:
        raise SheetError("الملف لا يحتوي على صفوف.")
    return frame.loc[:, ~frame.columns.duplicated()]


def _read_csv(data: bytes) -> pd.DataFrame:
    for encoding in ("utf-8-sig", "cp1256"):  # Excel العربي يحفظ غالبًا بـ cp1256
        try:
            text = data.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise SheetError("ترميز الملف غير معروف. احفظه بصيغة CSV UTF-8.")
    first = text.split("\n", 1)[0]
    return pd.read_csv(StringIO(text), sep=max(",;\t", key=first.count), nrows=MAX_ROWS)


def guess_columns(frame: pd.DataFrame) -> dict:
    """{الدور: اسم العمود أو None}: تطابق تام أولًا ثم احتواء."""
    keys, out = {c: normalize_ar(c.replace("_", " ")) for c in frame.columns}, {}
    for role, names in COLUMN_NAMES.items():
        wanted = [normalize_ar(n) for n in names]
        free = [c for c in keys if c not in out.values()]
        out[role] = next((c for n in wanted for c in free if keys[c] == n), None) or \
            next((c for n in wanted for c in free if len(n) > 3 and n in keys[c]), None)
    return out


def _years(values: pd.Series) -> pd.Series:
    number = pd.to_numeric(values, errors="coerce")
    plain = number.where(number.between(1990, 2100))
    dates = pd.to_datetime(values.where(plain.isna()), errors="coerce", format="mixed", dayfirst=True).dt.year
    return plain.fillna(dates.where(dates.between(1990, 2100)))


def analyze(frame: pd.DataFrame, columns: dict) -> pd.DataFrame:
    """صف لكل إعلان: title, text, year, country, job, verdict. بيانات الاتصال محجوبة."""
    if not (columns.get("title") or columns.get("text")):
        raise SheetError("اختر عمود اسم الوظيفة أو وصفها.")
    get = lambda role: (frame[columns[role]] if columns.get(role) else pd.Series([None] * len(frame), index=frame.index))
    def clean(column):
        text = column.fillna("").astype(str).str.strip()
        return text.map({t: redact_contacts(t) for t in text.unique()})  # النصوص تتكرر كثيرًا في ملفات الوظائف

    out = pd.DataFrame({"title": clean(get("title")), "text": clean(get("text")), "country": clean(get("country")),
                        "company": clean(get("company")), "link": get("link").fillna("").astype(str).str.strip()})
    out["year"] = _years(get("year")) if columns.get("year") else pd.NA
    out = out[(out["title"] != "") | (out["text"] != "")].reset_index(drop=True)
    if out.empty:
        raise SheetError("العمود المختار فارغ.")
    # المسمى أدق من الوصف، لذلك يُجرَّب أولًا
    seen = {t: match_job(t) for t in set(out["title"]) | set(out["text"])}
    found = [seen[t] or seen[d] for t, d in zip(out["title"], out["text"])]
    out["verdict"] = [JOBS[j]["verdict"] if j else "" for j in found]
    out["job"] = pd.Series(found, index=out.index, dtype=object)
    return out


def outlook(ads: pd.DataFrame) -> dict:
    """عدد إعلانات الملف في كل اتجاه، و'' لما لا نملك له دليلًا."""
    counts = ads["verdict"].value_counts()
    return {k: int(counts.get(k, 0)) for k in ("up", "new", "shift", "down", "")}


def yearly_share(ads: pd.DataFrame, job: str) -> pd.Series:
    """نسبة إعلانات الوظيفة من إعلانات كل سنة، حتى لا يخدعنا اختلاف حجم الملف بين السنوات."""
    dated = ads.dropna(subset=["year"])
    if dated.empty:
        return pd.Series(dtype=float)
    years = dated["year"].astype(int)
    return (dated["job"].eq(job).groupby(years).mean() * 100).sort_index()


def _damped(values: list, steps: int) -> list:
    """اتجاه خطي متخامد 15% سنويًا: لا يفترض أن النمو يستمر للأبد."""
    n = len(values)
    mean_x, mean_y = (n - 1) / 2, sum(values) / n
    slope = sum((i - mean_x) * (v - mean_y) for i, v in enumerate(values)) / sum((i - mean_x) ** 2 for i in range(n))
    out, level = [], values[-1]
    for step in range(1, steps + 1):
        level += slope * 0.85 ** step
        out.append(min(max(level, 0.0), 100.0))
    return out


def forecast(share: pd.Series, steps: int = 5) -> dict:
    """توقع نسبة الوظيفة بعد 5 سنوات مع اختبار بأثر رجعي. يلزم 5 سنوات متتالية على الأقل."""
    years = [int(y) for y in share.index]
    if len(years) < MIN_YEARS or years != list(range(years[0], years[0] + len(years))):
        raise SheetError(f"يلزم {MIN_YEARS} سنوات متتالية على الأقل لحساب توقع.")
    values = [float(v) for v in share]
    # نخفي كل سنة ونتوقعها مما قبلها، ثم نقارن بخط أساس بسيط: «العام القادم مثل هذا العام»
    tests = range(3, len(values))
    errors = [values[i] - _damped(values[:i], 1)[0] for i in tests]
    naive = [values[i] - values[i - 1] for i in tests]
    mae, base = (sum(map(abs, e)) / len(e) for e in (errors, naive))
    spread = 1.28 * (sum(e * e for e in errors) / len(errors)) ** 0.5
    points = {}
    for step, value in enumerate(_damped(values, steps), 1):
        margin = spread * step ** 0.5
        points[years[-1] + step] = (value, max(value - margin, 0.0), min(value + margin, 100.0))
    return {"points": points, "error": mae, "baseline": base, "beats_baseline": mae < base, "tests": len(errors)}


def template() -> bytes:
    """نموذج فارغ يوضح الأعمدة المقبولة."""
    rows = pd.DataFrame({"المسمى الوظيفي": ["مصمم تجربة مستخدم", "مدخل بيانات"],
                         "الوصف": ["تصميم واجهات تطبيق موبايل", "إدخال بيانات العملاء على النظام"],
                         "السنة": [2025, 2026], "المدينة": ["المنيا", "القاهرة"], "الشركة": ["شركة أ", "شركة ب"],
                         "رابط التقديم": ["https://example.com/1", "https://example.com/2"]})
    buffer = BytesIO()
    rows.to_excel(buffer, index=False)
    return buffer.getvalue()
