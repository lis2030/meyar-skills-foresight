"""الأدوات المتقدمة (للمشرف): الرادار والمكنز وJooble وفاحص الفجوة ومسار المكنز والتصدير."""
import json
import os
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
from engine import curriculum_gap, excel_exporter, foresight_radar, isced, jooble, roadmap_recommender
from engine.catalog import COURSE_EXAMPLES, DOMAINS, FUTURE_SKILLS, OBSOLETE_TERMS
from engine.thesaurus_search import Thesaurus, ingest_ads, skill_demand

REQUIRED_COLUMNS = {
    "learning_paths": ["path_id", "industry", "skills", "difficulty"],
    "courses": ["course_name", "related_skill", "course_url"],
    "resources": ["path_id", "resource"],
}
TOP_CHART = 15

def secret(name: str) -> str:
    """من أسرار Streamlit ثم متغيرات البيئة. لا يُستدعى إلا في مسارات المشرف."""
    try:
        value = st.secrets.get(name)
    except Exception:  # ملف الأسرار غائب أو تالف
        value = None
    value = value if isinstance(value, str) and value else os.getenv(name, "")
    return value.strip()


@st.cache_resource
def load_thesaurus():
    path = config.PROCESSED_DIR / "meta.json"
    has_raw = (config.RAW_DIR / "occupations_ar.csv").exists()
    old = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    # ملفات ESCO معالجة بالإصدار الأول وبلا ملفات خام تبقى كما هي، ويرقّيها Thesaurus عند القراءة
    if old.get("schema") != prep_esco.SCHEMA and (has_raw or old.get("mode") != "esco"):
        prep_esco.build(demo=not has_raw)
    meta = json.loads(path.read_text(encoding="utf-8"))
    return Thesaurus(), meta


@st.cache_data(ttl=3600, show_spinner="جارٍ تحميل بيانات الاستشراف...")
def load_foresight(offline: bool, scope: str = "world"):
    if offline:
        return foresight_radar.get_data(offline=True)
    # البيانات الحية تُكتب في نسخة مؤقتة حتى لا يتغير ما يراه الزوار
    with tempfile.TemporaryDirectory() as folder:
        copy = shutil.copy(config.PROCESSED_DIR / "foresight_cache.json", folder)
        return foresight_radar.get_data(offline=False, path=Path(copy), scope=scope,
                                        api_key=secret("OPENALEX_API_KEY"))


def fetch_jobs(keywords: str, country: str) -> dict:
    """بلا كاش مشترك: النتيجة تعيش في جلسة المشرف وحدها، وبيانات الاتصال تُحجب قبل حفظها."""
    result = jooble.search(keywords, country, *jooble.resolve_key(country, secret))
    if result["ads"]:
        result["ads"] = ingest_ads(pd.DataFrame(result["ads"])).to_dict("records")
    return result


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


def jooble_panel() -> list:
    """إعلانات حقيقية من Jooble للمشرف. تعيد قائمة إعلانات محفوظة في الجلسة الحالية فقط."""
    countries = [c for c in config.COUNTRIES if jooble.resolve_key(c, secret)[0]]
    if not countries:
        st.caption("لتفعيل Jooble أضف إلى أسرار Streamlit المفتاح JOOBLE_API_KEY، أو مفتاحًا لكل دولة "
                   "مثل JOOBLE_API_KEY_EG.")
        return []
    with st.form("jooble_form"):
        left, right = st.columns([3, 1])
        keywords = left.text_input("كلمات البحث في Jooble", "محاسب")
        country = right.selectbox("الدولة", countries, format_func=config.COUNTRIES.get)
        submitted = st.form_submit_button("جلب الإعلانات", icon=":material/cloud_download:")
    if submitted:
        try:
            st.session_state["jooble"] = {**fetch_jobs(keywords, country), "query": keywords, "country": country}
        except jooble.JoobleError as error:
            st.session_state.pop("jooble", None)
            st.error(str(error))
    result = st.session_state.get("jooble")
    if not result:
        return []
    st.caption(f"Jooble: {result['total']:,} إعلانًا لعبارة «{result['query']}» في "
               f"{config.COUNTRIES[result['country']]}، والمعروض {len(result['ads']):,}. "
               "النصوص مقتطفات مختصرة، فعدد مرات ذكر المهارات حد أدنى.")
    return result["ads"]


def render() -> None:
    thesaurus, meta = load_thesaurus()

    with st.sidebar:
        offline = st.toggle("وضع العرض الآمن (بلا اتصال)", value=True, key="offline") if auth.is_admin() else True
        scope = "world" if offline else st.selectbox("نطاق منشورات OpenAlex", list(config.SCOPES),
                                                     format_func=config.SCOPES.get, key="scope")
        status_slot = st.empty()
        brand = (st.selectbox("اسم البراند المقترح", config.BRAND_OPTIONS, key="brand")
                 if auth.is_admin() else config.BRAND_NAME)
        ui.html('<div class="side-stats">' + "".join(
            f"<div><span>{label}</span><b>{meta[key]:,}</b></div>"
            for label, key in (("الوظائف", "occupations"), ("المهارات", "skills"), ("العلاقات", "relations"))) + "</div>")

    data = load_foresight(offline, scope)
    patents = load_patents()
    radar = foresight_radar.radar_table(data, patents)
    thin = foresight_radar.thin_domains(data)
    momentum = dict(zip(radar["domain_id"], radar["مؤشر الزخم"]))

    live = not offline and data["source"] == "openalex" and not data.get("warning")
    scope_label = config.SCOPES.get(data.get("scope", "world"), "العالم")
    source_label = f"OpenAlex ({scope_label})" if data["source"] == "openalex" else "استرشادي"
    status_slot.html(f'<div class="status"><span class="dot {"live" if live else ""}"></span>'
                     f'{f"متصل مباشرة بـ OpenAlex: {scope_label}" if live else f"وضع العرض الآمن: كاش {source_label}"}</div>')

    notes = []
    if data["source"] == "illustrative":
        notes.append("اتجاهات النشر: " + config.ILLUSTRATIVE_NOTICE)
    if meta["mode"] == "demo":
        notes.append("المكنز: عينة تجريبية مكتوبة يدويًا وليست بيانات ESCO الرسمية.")
    NOTE = " ".join(notes)
    banner = NOTE
    if data["source"] == "illustrative":
        banner += f" تاريخ أول نسخة كاش: {config.ILLUSTRATIVE_CACHE_DATE}."

    st.caption(f"{len(radar):,} مجال بحث، ومنها {int((radar['التصنيف'] == 'صاعدة بقوة').sum()):,} تنمو بقوة. "
               "هذه الصفحة للمتخصصين، والأرقام الاسترشادية فيها لا تظهر للزوار.")
    for message in (data.get("warning"), banner):
        if message:
            ui.html(f'<div class="notice">{ui.icon("alert")}<span>{escape(message)}</span></div>')

    left, middle, right = st.columns([2, 3, 3])
    institution = left.text_input("المؤسسة", placeholder="مثال: جامعة القاهرة", max_chars=120,
                                  help="يظهر الاسم في تقاريرك أنت فقط ولا يُحفظ.")
    broad = middle.selectbox("المجال الواسع (ISCED-F 2013)", [*list(isced.BROAD)[1:], "00"], format_func=isced.label,
                             key="broad")
    field = right.selectbox("التخصص التفصيلي", [broad, *isced.detailed_of(broad)], key=f"field_{broad}",
                            format_func=lambda c: "كل تخصصات المجال" if len(c) == 2 else isced.label(c))

    radar_tab, market_tab, gap_tab, path_tab, export_tab = st.tabs(
        [":material/radar: رادار الاستشراف", ":material/travel_explore: المكنز ومرصد السوق",
         ":material/fact_check: فاحص فجوة المناهج", ":material/route: مسارك المهني 2030",
         ":material/dataset: التصدير والنموذج المؤسسي"])

    with radar_tab:
        base, last = data["years"][-5], data["years"][-1]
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
        if thin:
            st.caption(f"استُبعدت لقلة المنشورات (أقل من {config.MIN_YEARLY_WORKS} في سنة واحدة على الأقل): "
                       + "، ".join(DOMAINS.get(d, (d,))[0] for d in thin) + ".")
        ui.section("مؤشر الزخم حسب المجال", "radar")
        shown = radar
        if st.checkbox(f"مجالات الاستشراف المرتبطة بـ «{isced.BROAD[broad]}» فقط", key="only_field"):
            shown = radar[[foresight_radar.in_field(d, broad) for d in radar["domain_id"]]]
            if shown.empty:
                st.caption("لا توجد مجالات مقيسة لهذا التخصص في البيانات الحالية، والمعروض كل المجالات.")
                shown = radar
        st.plotly_chart(ui.momentum_chart(shown.head(TOP_CHART)), width="stretch", config={"displayModeBar": False})
        if len(shown) > TOP_CHART:
            st.caption(f"الرسم لأعلى {TOP_CHART} مجالًا، والجدول لكل المجالات وعددها {len(shown)}.")
        ui.table(["المجال", f"N{base}", f"N{last}", f"CAGR {period}", "التسارع (نقطة مئوية)", "الزخم", "التصنيف"], [
            [escape(r["المجال"]), f"{counts_by_domain[r['domain_id']][-5]:,}", f"{r['أحدث عدد']:,}",
             ui.ltr(f"{r['CAGR']:.1%}"), ui.ltr(f"{r['التسارع'] * 100:+.1f}"),
             f"<b>{r['مؤشر الزخم']:.1f}</b>", ui.pill(r["التصنيف"], ui.CATEGORY_TONE[r["التصنيف"]])]
            for r in shown.to_dict("records")])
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
                        f'<span>المعرّف: {ui.ltr(uri)}</span>'
                        f'<span>المجالات (ربط تقريبي): '
                        f'{escape("، ".join(isced.FIELDS[c] for c in isced.split_tags(chosen["isced_f"]) if isced.is_code(c)) or "—")}'
                        f'</span></div>')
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
        uploads, api_ads = [], []
        if auth.is_admin():
            api_ads = jooble_panel()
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
        # الأمثلة الاسترشادية لا تُخلط بإعلانات فعلية حتى لا تشوّه نسب الطلب
        snapshot = pd.read_csv(config.PROCESSED_DIR / "market_snapshot.csv")
        real = [pd.DataFrame(api_ads)] if api_ads else []
        try:
            real += [pd.read_csv(f) for f in uploads]
            ads = ingest_ads(*real) if real else ingest_ads(snapshot)
        except (ValueError, UnicodeDecodeError) as error:
            st.error(f"تعذر قراءة الملف: {error}")
            real = real[:1] if api_ads else []
            ads = ingest_ads(*real) if real else ingest_ads(snapshot)
        analyzed = [thesaurus.analyze_ad(t) for t in ads["text"].head(2000)]
        ads["المسمى الموحد"] = [a["المسمى الموحد"] for a in analyzed] + [""] * (len(ads) - len(analyzed))
        demand = skill_demand([a["المهارات المذكورة"] for a in analyzed])
        if real and not demand.empty:
            ui.section("المهارات الأكثر ذكرًا في الإعلانات المعروضة", "radar")
            ui.table(["المهارة", "عدد الإعلانات", f"النسبة من {len(analyzed):,}"], [
                [escape(r["المهارة"]), f"{r['عدد الإعلانات']:,}", ui.ltr(f"{r['النسبة']:.0%}")]
                for r in demand.head(12).to_dict("records")])
        st.caption(("إعلانات مستوردة في جلستك الحالية فقط ولا يراها الزوار." if real else
                    "اللقطة المرفقة أمثلة استرشادية وليست إعلانات حقيقية.")
                   + (f" يعرض الجدول أول 100 إعلان من {len(ads):,}." if len(ads) > 100 else ""))
        ui.table(["نص الإعلان", "المسمى الموحد", "الدولة", "المصدر"], [
            [escape(str(r["text"])) + (f' <a href="{escape(r["link"])}" target="_blank" rel="noopener">عرض الإعلان</a>'
                                       if r["link"] else ""), escape(r["المسمى الموحد"]),
             *(f'<span class="nowrap">{escape(str(r[k]))}</span>' for k in ("country", "source"))]
            for r in ads.head(100).to_dict("records")])

    with gap_tab:
        ui.section("فحص توصيف مقرر أو لائحة", "file")
        left, right = st.columns([3, 2], gap="large")
        with left:
            st.caption(f"المجال المختار: {isced.path_label(field)}")
            course = st.text_input("اسم المقرر", COURSE_EXAMPLES[broad][0], key=f"course_{broad}")
            description = st.text_area("توصيف المقرر أو اللائحة", COURSE_EXAMPLES[broad][1], height=180,
                                       key=f"description_{broad}")
        if description.strip():
            result = curriculum_gap.analyze(description, field, momentum)
            with right:
                st.plotly_chart(ui.coverage_donut(result["coverage"]), width="stretch", config={"displayModeBar": False})
            high = sum(m["الأولوية"] == "عالية" for m in result["missing"])
            ui.kpi_row(
                ui.render_kpi_card("مهارات مغطاة", f"{len(result['covered']):,}", "مغطى", "up",
                                   f"تخصصية {result['specialised'][0]} من {result['specialised'][1]}، "
                                   f"وأفقية {result['transversal'][0]} من {result['transversal'][1]}"),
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
                ui.table(["المهارة", "النوع", "الحالة", "مؤشر الزخم", "الأولوية"], [
                    [escape(s["المهارة"]), s["النوع"], ui.pill(state, tone), f"<b>{ui.score(s['مؤشر الزخم'])}</b>",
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
                f"برموز ISCED-F (وليست من مكنز الـ {meta['skills']:,}{sample}). المطابقة بالكلمات المفتاحية دون أوزان "
                f"للتخصصات. تقيس النتيجة نص مقرر واحد (المثال المعروض مقرر تمهيدي) وتحتاج مراجعة أستاذ متخصص. "
                f"قائمة «المحتوى المتقادم» (عدد مصطلحاتها {len(OBSOLETE_TERMS)}) أولية ومُعدّة يدويًا بانتظار اعتماد "
                f"لجان الأقسام.")
            ui.html(f'<div class="notice">{ui.icon("alert")}<span><b>حدود النتيجة:</b> {escape(limits)}</span></div>')
            report = curriculum_gap.report_html(result, course, f"{NOTE} حدود النتيجة: {limits}", meta["mode"],
                                                institution)
            st.download_button("تنزيل تقرير A4", branded(report, brand),
                               "curriculum_report.html", "text/html", icon=":material/download:")

    with path_tab:
        ui.section("خريطة تعلمك حتى سنة التخرج", "route")
        st.caption(f"المجال المختار: {isced.path_label(field)}")
        left, right = st.columns(2)
        year = right.selectbox("سنة التخرج", config.GRADUATION_YEARS, index=3)
        occ = thesaurus.occupations
        suited = thesaurus.for_field(field)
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
            roadmap = roadmap_recommender.build_roadmap(thesaurus, target, field, year, owned_list, hours,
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
                               branded(roadmap_recommender.roadmap_html(roadmap, names[target], NOTE, meta["mode"],
                                                                institution), brand),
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
            [ui.ltr("B2U SaaS"), "الجامعات الحكومية والخاصة والأهلية ووحدات الجودة ومراكز التطوير المهني", ui.pill("اشتراك سنوي", "up")],
            [ui.ltr("B2B / B2G"), "الوزارات وشركات التوظيف", ui.pill("مؤشرات وAPIs ومكنز موطّن", "info")],
            [ui.ltr("Freemium B2C"), "الطلاب والباحثون عن عمل", ui.pill("مجاني مع خدمات مدفوعة")],
        ])

    esco_note = (f'<span>{escape(config.ESCO_DEMO_FOOTER)}</span>' if meta["mode"] == "demo" else
                 f'<span>{ui.ltr(config.ESCO_ATTRIBUTION)}</span><span>{escape(config.ESCO_MODIFIED_NOTICE)}</span>')
    ui.html(f'<div class="site-footer"><span>{escape(brand)} — {escape(institution.strip() or config.INSTITUTION)}</span>{esco_note}</div>')
