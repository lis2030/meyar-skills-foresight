"""واجهة Streamlit. التشغيل: streamlit run app.py"""
import json
import shutil
import tempfile
from html import escape
from pathlib import Path

import pandas as pd
import streamlit as st

import auth
import config
import prep_esco
import ui
from engine import curriculum_gap, excel_exporter, foresight_radar, roadmap_recommender
from engine.catalog import DOMAINS, FACULTIES, FUTURE_SKILLS, OBSOLETE_TERMS
from engine.thesaurus_search import Thesaurus, ingest_ads

REQUIRED_COLUMNS = {
    "learning_paths": ["path_id", "industry", "skills", "difficulty"],
    "courses": ["course_name", "related_skill", "course_url"],
    "resources": ["path_id", "resource"],
}

st.set_page_config(page_title=st.session_state.get("brand", config.BRAND_NAME) if auth.is_admin()
                   else config.BRAND_NAME, page_icon="🧭", layout="wide", initial_sidebar_state="expanded")
st.html(f"<style>{(config.ROOT / 'assets' / 'style.css').read_text(encoding='utf-8')}</style>")


@st.cache_resource
def load_thesaurus():
    if not (config.PROCESSED_DIR / "meta.json").exists():
        prep_esco.build(demo=not (config.RAW_DIR / "occupations_ar.csv").exists())
    meta = json.loads((config.PROCESSED_DIR / "meta.json").read_text(encoding="utf-8"))
    return Thesaurus(), meta


@st.cache_data(ttl=3600, show_spinner="جارٍ تحميل بيانات الاستشراف...")
def load_foresight(offline: bool):
    if offline:
        return foresight_radar.get_data(offline=True)
    # البيانات الحية تُكتب في نسخة مؤقتة حتى لا يتغير ما يراه الزوار
    with tempfile.TemporaryDirectory() as folder:
        copy = shutil.copy(config.PROCESSED_DIR / "foresight_cache.json", folder)
        return foresight_radar.get_data(offline=False, path=Path(copy))


@st.cache_data
def build_excel(mode: str):
    return excel_exporter.export_thesaurus(load_thesaurus()[0], mode)


def load_user_frames():
    """ملفات المستخدم مع التحقق من الأعمدة حتى لا يتعطل العرض بملف ناقص."""
    try:
        frames = roadmap_recommender.load_user_data()
    except (ValueError, UnicodeDecodeError) as error:
        st.error(f"تعذر قراءة ملفات data/user: {error}")
        return dict.fromkeys(REQUIRED_COLUMNS)
    for name, columns in REQUIRED_COLUMNS.items():
        if frames[name] is not None:
            absent = [c for c in columns if c not in frames[name].columns]
            if absent:
                st.error(f"الملف {name}.csv ينقصه: {', '.join(absent)}")
                frames[name] = None
    return frames


def load_patents():
    try:
        return foresight_radar.load_patents()
    except (KeyError, ValueError, TypeError, UnicodeDecodeError) as error:
        st.error(f"تعذر قراءة patents.csv (الأعمدة: domain_id, year, count): {error}")
        return {}


def branded(page: str, brand: str) -> str:
    return page.replace(f"{escape(config.BRAND_NAME)} |", f"{escape(brand)} |")


thesaurus, meta = load_thesaurus()

with st.sidebar:
    brand_slot = st.empty()
    offline = st.toggle("وضع العرض الآمن (بلا اتصال)", value=True, key="offline") if auth.is_admin() else True
    status_slot = st.empty()
    brand = (st.selectbox("اسم البراند المقترح", config.BRAND_OPTIONS, key="brand")
             if auth.is_admin() else config.BRAND_NAME)
    brand_slot.html(f'<div class="side-brand">{ui.logo(38)}<div>{escape(brand)}'
                    f'<small>لوحة التحكم التنفيذية</small></div></div>')
    ui.html('<div class="side-stats">' + "".join(
        f"<div><span>{label}</span><b>{meta[key]:,}</b></div>"
        for label, key in (("الوظائف", "occupations"), ("المهارات", "skills"), ("العلاقات", "relations"))) + "</div>")
    auth.sidebar_panel()

data = load_foresight(offline)
patents = load_patents()
radar = foresight_radar.radar_table(data, patents)
momentum = dict(zip(radar["domain_id"], radar["مؤشر الزخم"]))

live = not offline and data["source"] == "openalex" and not data.get("warning")
source_label = "OpenAlex" if data["source"] == "openalex" else "استرشادي"
status_slot.html(f'<div class="status"><span class="dot {"live" if live else ""}"></span>'
                 f'{"متصل مباشرة بـ OpenAlex" if live else f"وضع العرض الآمن: كاش {source_label}"}</div>')

notes = []
if data["source"] == "illustrative":
    notes.append("اتجاهات النشر: " + config.ILLUSTRATIVE_NOTICE)
if meta["mode"] == "demo":
    notes.append("المكنز: عينة تجريبية مكتوبة يدويًا وليست بيانات ESCO الرسمية.")
NOTE = " ".join(notes)
banner = NOTE
if data["source"] == "illustrative":
    banner += f" تاريخ أول نسخة كاش: {config.ILLUSTRATIVE_CACHE_DATE}."

ui.hero(brand, [(f"{len(radar):,}", "مجالًا تحت الرصد"),
                (f"{int((radar['التصنيف'] == 'صاعدة بقوة').sum()):,}", "مجالات صاعدة بقوة"),
                (f"{len(FACULTIES):,}", "كليات مشمولة")])
for message in (data.get("warning"), banner):
    if message:
        ui.html(f'<div class="notice">{ui.icon("alert")}<span>{escape(message)}</span></div>')

radar_tab, market_tab, gap_tab, path_tab, export_tab = st.tabs(
    [":material/radar: رادار الاستشراف", ":material/travel_explore: المكنز ومرصد السوق",
     ":material/fact_check: فاحص فجوة المناهج", ":material/route: مسارك المهني 2030",
     ":material/dataset: التصدير والنموذج المؤسسي"])

with radar_tab:
    first, base, last = data["years"][0], data["years"][-5], data["years"][-1]
    period = ui.isolate(f"{base}–{last}")
    counts_by_domain = {d: entry["counts"] for d, entry in data["domains"].items()}
    top = radar.iloc[0]
    fastest = radar.loc[radar["CAGR"].idxmax()]
    cautious = int(radar["التصنيف"].isin(["منحسرة", "معرضة للتشبع"]).sum())
    ui.kpi_row(
        ui.render_kpi_card("أعلى زخم", top["المجال"], f"{top['مؤشر الزخم']:.1f} من 100", "up", top["التصنيف"]),
        ui.render_kpi_card("أسرع نمو سنوي", f"{fastest['CAGR']:.1%}", fastest["المجال"], "info",
                           f"CAGR {period}: من {counts_by_domain[fastest['domain_id']][-5]:,} "
                           f"إلى {fastest['أحدث عدد']:,}"),
        ui.render_kpi_card("مجالات تحتاج حذرًا", f"{cautious:,}", "تشبع أو انحسار", "down", "تراجع أو تباطؤ النمو"))
    with st.expander("كيف نحسب المؤشرات؟"):
        st.markdown(f"**مؤشر الزخم** (من 100): 70% من النمو و30% من التسارع"
                    f"{'، مع وزن 30% للبراءات عند توفرها' if patents else ''}. "
                    f"**CAGR**: معدل النمو السنوي المركب للمنشورات على 4 سنوات ({period}).")
        st.code(f"""CAGR         = (N{last} / N{base}) ^ (1/4) - 1
recent       = (N{last} / N{last - 2}) ^ (1/2) - 1
previous     = (N{last - 2} / N{base}) ^ (1/2) - 1
acceleration = recent - previous                  (percentage points)

g = clip((CAGR + 0.10) / 0.60, 0, 1)              (-10% .. +50%)
a = clip((acceleration + 0.30) / 0.60, 0, 1)      (-30 .. +30 points)
momentum = 100 x (0.7 g + 0.3 a)

with patents: 0.7 x publications momentum + 0.3 x patents momentum""", language=None)
        st.markdown("التسارع: نمو آخر سنتين ناقص نمو السنتين السابقتين، ووحدته **نقطة مئوية**. "
                    "إذا كان عدد سنة البداية صفرًا يُحتسب النمو صفرًا.")
        st.markdown("**تنبيه:** الأوزان والحدود وعتبات التصنيف اختيارات تصميمية أولية لم تُتحقق تجريبيًا بعد.")
    st.caption(config.FORECAST_NOTICE + " براءات الاختراع: "
               + ("مدمجة من data/user/patents.csv." if patents else "غير مدمجة بعد (تحتاج مصدرًا مرخصًا)."))
    ui.section("مؤشر الزخم حسب المجال", "radar")
    st.plotly_chart(ui.momentum_chart(radar), width="stretch", config={"displayModeBar": False})
    ui.table(["المجال", f"N{base}", f"N{last}", f"CAGR {period}", "التسارع (نقطة مئوية)", "الزخم", "التصنيف"], [
        [escape(r["المجال"]), f"{counts_by_domain[r['domain_id']][-5]:,}", f"{r['أحدث عدد']:,}",
         ui.ltr(f"{r['CAGR']:.1%}"), ui.ltr(f"{r['التسارع'] * 100:+.1f}"),
         f"<b>{r['مؤشر الزخم']:.1f}</b>", ui.pill(r["التصنيف"], ui.CATEGORY_TONE[r["التصنيف"]])]
        for r in radar.to_dict("records")], full=True)
    ui.section("مسار مجال بعينه", "route")
    domain = st.selectbox("تفاصيل مجال", list(data["domains"]), format_func=lambda d: DOMAINS.get(d, (d,))[0])
    counts = data["domains"][domain]["counts"]
    scenario = st.checkbox("إظهار السيناريو الاسترشادي حتى 2031 (امتداد حسابي وليس تنبؤًا)", key="scenario")
    future = foresight_radar.project(counts, data["years"][-1]) if scenario else {}
    st.plotly_chart(ui.trend_chart(data["years"], counts, future,
                                   "استرشادي" if data["source"] == "illustrative" else "مرصود"),
                    width="stretch", config={"displayModeBar": False})

with market_tab:
    left, right = st.columns(2, gap="large")
    with left:
        ui.section("البحث في المكنز", "search")
        query = st.text_input("مسمى وظيفي", "محلل بيانات")
        found = thesaurus.search(query)
        if found.empty:
            st.write("لا توجد نتائج.")
        else:
            uri = st.selectbox("النتائج", found["occupation_uri"],
                               format_func=dict(zip(found["occupation_uri"], found["prefLabel_ar"])).get)
            chosen = found[found["occupation_uri"] == uri].iloc[0]
            ui.html(f'<div class="meta"><span>رمز ISCO: {ui.ltr(chosen["isco_group"] or "—")}</span>'
                    f'<span>المعرّف: {ui.ltr(uri)}</span></div>')
            ui.table(["المهارة", "العلاقة"], [
                [escape(r.prefLabel_ar), ui.pill(excel_exporter.RELATION_AR.get(r.relation_type, r.relation_type),
                                                 "up" if r.relation_type == "essential" else "info")]
                for r in thesaurus.skills_for(uri).itertuples()])
    with right:
        ui.section("محلل إعلان وظيفة", "file")
        ad = st.text_area("نص الإعلان", "مطلوب محلل بيانات حديث التخرج، دوام كامل، عن بعد، خبرة في بايثون")
        if ad.strip():
            result = thesaurus.analyze_ad(ad)
            result.pop("occupation_uri")
            mentioned = result.pop("المهارات المذكورة")
            rows = [[escape(k), f"<b>{escape(v)}</b>"] for k, v in result.items()]
            rows.append(["المهارات المذكورة", " ".join(ui.pill(m, "info") for m in mentioned) or "لا يوجد"])
            ui.table(["الوجه", "القيمة"], rows)
            ui.highlight("أين وردت المهارات في النص", ad,
                         [("hit", [k for s in FUTURE_SKILLS if s["name"] in mentioned for k in s["keywords"]])])

    ui.section("محرك جمع بيانات متعدد المصادر", "layers")
    uploads = []
    if auth.is_admin():
        ui.html(f'<div class="explain"><span>ملفات CSV من مصادر مرخصة: عمود {ui.ltr("text")} إلزامي، '
                f'والعمودان {ui.ltr("source")} و {ui.ltr("country")} اختياريان.</span></div>')
        ui.html(f'<div class="notice">{ui.icon("alert")}<span><b>لا ترفع أي بيانات شخصية أو أرقام هواتف</b>، '
                f'التزامًا بقانون حماية البيانات الشخصية رقم 151 لسنة 2020.</span></div>')
        for upload in st.file_uploader("استيراد إعلانات وظائف", type="csv", accept_multiple_files=True,
                                       max_upload_size=config.MAX_UPLOAD_MB) or []:
            if upload.size > config.MAX_UPLOAD_MB * 1024 * 1024:
                st.error(f"الملف {upload.name} أكبر من {config.MAX_UPLOAD_MB} ميجابايت ولم يُستورد.")
            else:
                uploads.append(upload)
    frames = [pd.read_csv(config.PROCESSED_DIR / "market_snapshot.csv")]
    try:
        frames += [pd.read_csv(f) for f in uploads]
        ads = ingest_ads(*frames)
    except (ValueError, UnicodeDecodeError) as error:
        st.error(f"تعذر قراءة الملف: {error}")
        ads = ingest_ads(frames[0])
    ads["المسمى الموحد"] = [thesaurus.analyze_ad(t)["المسمى الموحد"] for t in ads["text"].astype(str).head(2000)] + \
        [""] * max(len(ads) - 2000, 0)
    st.caption("اللقطة المرفقة أمثلة استرشادية وليست إعلانات حقيقية."
               + (f" يعرض الجدول أول 100 إعلان من {len(ads):,}." if len(ads) > 100 else ""))
    ui.table(["نص الإعلان", "المسمى الموحد", "الدولة", "المصدر"], [
        [escape(str(r["text"])), escape(r["المسمى الموحد"]),
         *(f'<span class="nowrap">{escape(str(r[k]))}</span>' for k in ("country", "source"))]
        for r in ads.head(100).to_dict("records")])

with gap_tab:
    ui.section("فحص توصيف مقرر أو لائحة", "file")
    left, right = st.columns([3, 2], gap="large")
    with left:
        faculty = st.selectbox("الكلية", list(FACULTIES), format_func=FACULTIES.get, key="gap_faculty")
        course = st.text_input("اسم المقرر", "مقدمة في تنظيم المعلومات")
        description = st.text_area("توصيف المقرر أو اللائحة", height=180, value=(
            "يتناول المقرر الفهرسة البطاقية وقواعد AACR2، ومبادئ الميتاداتا واسترجاع المعلومات، وتحليل البيانات."))
    if description.strip():
        result = curriculum_gap.analyze(description, faculty, momentum)
        with right:
            st.plotly_chart(ui.coverage_donut(result["coverage"]), width="stretch", config={"displayModeBar": False})
        high = sum(m["الأولوية"] == "عالية" for m in result["missing"])
        ui.kpi_row(
            ui.render_kpi_card("مهارات مغطاة", f"{len(result['covered']):,}", "مغطى", "up", FACULTIES[faculty]),
            ui.render_kpi_card("مهارات ناقصة", f"{len(result['missing']):,}", f"{high:,} عالية الأولوية", "down",
                               "مرتبة حسب الزخم"),
            ui.render_kpi_card("محتوى متقادم", f"{len(result['obsolete']):,}", "يحتاج مراجعة", "warn",
                               "مصطلحات مرصودة"))
        found_names = {s["المهارة"] for s in result["covered"]}
        ui.highlight("ما التقطه الفاحص من النص (أخضر: مهارة، أحمر: مصطلح متقادم)", description,
                     [("hit", [k for s in FUTURE_SKILLS if s["name"] in found_names for k in s["keywords"]]),
                      ("old", [o["المصطلح"] for o in result["obsolete"]])])
        ui.baskets([
            ("مغطاة في النص", "up", [s["المهارة"] for s in result["covered"]]),
            ("ناقصة: أولوية عالية", "down", [s["المهارة"] for s in result["missing"] if s["الأولوية"] == "عالية"]),
            ("ناقصة: أولوية أقل", "warn", [s["المهارة"] for s in result["missing"] if s["الأولوية"] != "عالية"])])
        ui.html(f'<div class="explain"><span><b>الأولوية حسب مؤشر الزخم:</b> '
                f'{ui.pill("عالية", "down")} 65 فأكثر، {ui.pill("متوسطة", "warn")} من 45 إلى أقل من 65، '
                f'{ui.pill("عادية", "info")} أقل من 45. (تصنيف الرادار مبني على النمو، وهو مقياس مختلف.)</span></div>')
        with st.expander("الجدول التفصيلي بمؤشر الزخم"):
            ui.table(["المهارة", "الحالة", "مؤشر الزخم", "الأولوية"], [
                [escape(s["المهارة"]), ui.pill(state, tone), f"<b>{s['مؤشر الزخم']:.1f}</b>",
                 ui.pill(s["الأولوية"], ui.PRIORITY_TONE[s["الأولوية"]])]
                for state, tone, skills in (("ناقصة", "down", result["missing"]), ("مغطاة", "up", result["covered"]))
                for s in skills], full=True)
        if result["obsolete"]:
            ui.section("المحتويات المتقادمة", "alert")
            ui.table(["المصطلح", "المقترح"],
                     [[escape(o["المصطلح"]), escape(o["المقترح"])] for o in result["obsolete"]])
        ui.section("التوصيات", "route")
        for item in result["recommendations"]:
            st.markdown(f"- {item}")
        skills_total = len(result["covered"]) + len(result["missing"])
        sample = " التجريبي" if meta["mode"] == "demo" else ""
        limits = (
            f"المهارات الـ {skills_total} مأخوذة من قائمة منفصلة تضم {len(FUTURE_SKILLS)} مهارة مستقبلية موسومة "
            f"بالكلية (وليست من مكنز الـ {meta['skills']:,}{sample}). المطابقة بالكلمات المفتاحية دون أوزان "
            f"للكليات. تقيس النتيجة نص مقرر واحد (المثال المعروض مقرر تمهيدي) وتحتاج مراجعة أستاذ متخصص. "
            f"قائمة «المحتوى المتقادم» ({len(OBSOLETE_TERMS)} مصطلحات) أولية ومُعدّة يدويًا بانتظار اعتماد "
            f"لجان الأقسام.")
        ui.html(f'<div class="notice">{ui.icon("alert")}<span><b>حدود النتيجة:</b> {escape(limits)}</span></div>')
        report = curriculum_gap.report_html(result, course, f"{NOTE} حدود النتيجة: {limits}", meta["mode"])
        st.download_button("تنزيل تقرير A4", branded(report, brand),
                           "curriculum_report.html", "text/html", icon=":material/download:")

with path_tab:
    ui.section("خريطة تعلمك حتى سنة التخرج", "route")
    left, right = st.columns(2)
    faculty = left.selectbox("كليتك", list(FACULTIES), format_func=FACULTIES.get, key="path_faculty")
    year = right.selectbox("سنة التخرج", config.GRADUATION_YEARS, index=3)
    occ = thesaurus.occupations
    suited = occ[occ["faculties"].str.contains(faculty)]
    suited = suited if not suited.empty else occ
    names = dict(zip(occ["occupation_uri"], occ["prefLabel_ar"]))
    wanted = left.text_input("ابحث عن مهنة (اختياري)")
    options = thesaurus.search(wanted)["occupation_uri"] if wanted else suited["occupation_uri"]
    target = right.selectbox("المهنة المستهدفة", list(options), format_func=names.get)
    owned = left.text_input("مهاراتك الحالية (افصل بفاصلة)", "تحليل البيانات")
    hours = right.slider("ساعات التعلم أسبوعيًا", 1, 30, 6)
    user_data = load_user_frames()
    owned_list = roadmap_recommender.safe_list(owned)
    if target:
        roadmap = roadmap_recommender.build_roadmap(thesaurus, target, faculty, year, owned_list, hours,
                                                    momentum, user_data["courses"])
        feasible = roadmap["feasible"]
        ui.kpi_row(
            ui.render_kpi_card("إجمالي الساعات", f"{roadmap['total_hours']:,}",
                               f"{ui.counted(hours, 'hour')} أسبوعيًا", "info"),
            ui.render_kpi_card("المدة المطلوبة", ui.counted(roadmap["needed_months"], "month"),
                               f"بمعدل {ui.counted(hours, 'hour')} أسبوعيًا", "info"),
            ui.render_kpi_card("المتاح حتى التخرج", ui.counted(roadmap["available_months"], "month"),
                               "الخطة ممكنة" if feasible else "زد ساعاتك", "up" if feasible else "down",
                               f"حتى يونيو {year}"))
        ui.first_90_days(roadmap["phases"], hours)
        ui.timeline(roadmap["phases"], roadmap_recommender.PHASES[3], roadmap_recommender.PROJECT_HOURS)
        st.download_button("تنزيل خريطتي (A4)",
                           branded(roadmap_recommender.roadmap_html(roadmap, names[target], NOTE, meta["mode"]), brand),
                           "roadmap.html", "text/html", icon=":material/download:")

    paths = user_data["learning_paths"]
    if paths is not None:
        ui.section("مسارات الصناعات الإبداعية والثقافية (النظام السابق)", "layers")
        industry = st.selectbox("المجال المهني", sorted(paths["industry"].dropna().astype(str).unique()))
        level = st.slider("مستواك", 1, 3, 2)
        try:
            matches = roadmap_recommender.match_paths(paths, owned_list, industry, level)
        except (ValueError, TypeError):
            matches = []
            st.error("عمود difficulty في learning_paths.csv يجب أن يكون 1 أو 2 أو 3.")
        if not matches:
            st.write("لا توجد مسارات مطابقة.")
        resources = user_data["resources"]
        for match in matches[:10]:
            with st.expander(f"مسار {match['path_id']} — توافق {match['match_percentage']}%"):
                st.write("المهارات المطلوبة: " + "، ".join(match["skills"]))
                if resources is not None:
                    for item in resources[resources["path_id"].astype(str) == str(match["path_id"])]["resource"]:
                        st.write(item)

with export_tab:
    ui.section("تصدير المكنز", "layers")
    if not auth.is_admin():
        st.caption("تصدير المكنز الكامل متاح للمشرف فقط.")
    elif st.button("تجهيز ملف Excel", icon=":material/table_view:"):
        st.download_button("تنزيل .xlsx", build_excel(meta["mode"]), "thesaurus.xlsx",
                           "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                           icon=":material/download:")
    ui.section("النموذج المؤسسي", "file")
    ui.table(["النموذج", "العميل", "الإيراد"], [
        [ui.ltr("B2U SaaS"), "الجامعات ووحدات الجودة ومراكز التطوير المهني", ui.pill("اشتراك سنوي", "up")],
        [ui.ltr("B2B / B2G"), "الوزارات وشركات التوظيف", ui.pill("مؤشرات وAPIs ومكنز موطّن", "info")],
        [ui.ltr("Freemium B2C"), "الطلاب والباحثون عن عمل", ui.pill("مجاني مع خدمات مدفوعة")],
    ])

esco_note = (f'<span>{escape(config.ESCO_DEMO_FOOTER)}</span>' if meta["mode"] == "demo" else
             f'<span>{ui.ltr(config.ESCO_ATTRIBUTION)}</span><span>{escape(config.ESCO_MODIFIED_NOTICE)}</span>')
ui.html(f'<div class="site-footer"><span>{escape(brand)} — {escape(config.INSTITUTION)}</span>{esco_note}</div>')
