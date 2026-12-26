"""واجهة Streamlit. التشغيل: streamlit run app.py"""
import json

import pandas as pd
import plotly.express as px
import streamlit as st

import config
import prep_esco
from engine import curriculum_gap, excel_exporter, foresight_radar, roadmap_recommender
from engine.catalog import DOMAINS, FACULTIES
from engine.thesaurus_search import Thesaurus, ingest_ads

st.set_page_config(page_title=config.BRAND_NAME, page_icon="🧭", layout="wide")
C = config.COLORS
st.markdown(f"""<style>
@import url('https://fonts.googleapis.com/css2?family=Cairo:wght@400;600;800&display=swap');
.stApp {{direction:rtl; text-align:right; background:{C['light']}; color:{C['navy']};}}
.stApp h1,.stApp h2,.stApp h3,.stApp p,.stApp label,.stApp li,.stApp button,.stApp input,.stApp textarea {{font-family:'Cairo',sans-serif;}}
.stApp h1,.stApp h2,.stApp h3 {{color:{C['navy']}; text-align:right;}}
[data-testid="stSidebar"] {{border-left:3px solid {C['teal']};}}
.js-plotly-plot, [data-testid="stSlider"] {{direction:ltr;}}
</style>""", unsafe_allow_html=True)


@st.cache_resource
def load_thesaurus():
    if not (config.PROCESSED_DIR / "meta.json").exists():
        prep_esco.build(demo=not (config.RAW_DIR / "occupations_ar.csv").exists())
    meta = json.loads((config.PROCESSED_DIR / "meta.json").read_text(encoding="utf-8"))
    return Thesaurus(), meta


@st.cache_data(ttl=3600, show_spinner="جارٍ تحميل بيانات الاستشراف...")
def load_foresight(offline: bool):
    return foresight_radar.get_data(offline=offline)


@st.cache_data
def build_excel(mode: str):
    return excel_exporter.export_thesaurus(load_thesaurus()[0], mode)


thesaurus, meta = load_thesaurus()

with st.sidebar:
    st.title(f"🧭 {config.BRAND_NAME}")
    st.caption(config.BRAND_TAGLINE)
    offline = st.toggle("وضع العرض الآمن (Demo Offline Mode)", value=True)

data = load_foresight(offline)
patents = foresight_radar.load_patents()
table = foresight_radar.radar_table(data, patents)
momentum = dict(zip(table["domain_id"], table["مؤشر الزخم"]))

notes = []
if data["source"] == "illustrative":
    notes.append("اتجاهات النشر: " + config.ILLUSTRATIVE_NOTICE)
if meta["mode"] == "demo":
    notes.append("المكنز: عينة تجريبية مكتوبة يدويًا وليست بيانات ESCO الرسمية.")
NOTE = " ".join(notes)

with st.sidebar:
    st.metric("الوظائف", f"{meta['occupations']:,}")
    st.metric("المهارات", f"{meta['skills']:,}")
    st.metric("العلاقات", f"{meta['relations']:,}")

st.title(f"{config.BRAND_NAME} — {config.INSTITUTION}")
if data.get("warning"):
    st.warning(data["warning"])
if NOTE:
    st.info(NOTE)

radar_tab, market_tab, gap_tab, path_tab, export_tab = st.tabs(
    ["📡 رادار الاستشراف", "🗂️ المكنز ومرصد السوق", "📋 فاحص فجوة المناهج", "🎯 مسارك المهني 2030",
     "📦 التصدير والنموذج المؤسسي"])

with radar_tab:
    st.caption(config.FORECAST_NOTICE)
    st.caption("براءات الاختراع: " + ("مدمجة من data/user/patents.csv" if patents else "غير مدمجة بعد (تحتاج مصدرًا مرخصًا)."))
    chart = px.bar(table.iloc[::-1], x="مؤشر الزخم", y="المجال", color="التصنيف", orientation="h", height=500,
                   color_discrete_map=dict(zip(foresight_radar.CATEGORIES, [C["teal"], C["navy"], C["amber"], C["red"]])))
    st.plotly_chart(chart)
    shown = table.drop(columns="domain_id")
    shown = shown.assign(CAGR=shown["CAGR"].map("{:.1%}".format), التسارع=shown["التسارع"].map("{:+.1%}".format),
                         **{"أحدث عدد": shown["أحدث عدد"].map("{:,}".format)})
    st.dataframe(shown, hide_index=True)
    domain = st.selectbox("تفاصيل مجال", list(data["domains"]), format_func=lambda d: DOMAINS.get(d, (d,))[0])
    counts = data["domains"][domain]["counts"]
    future = foresight_radar.project(counts, data["years"][-1])
    series = pd.DataFrame({"السنة": data["years"] + list(future), "المنشورات": counts + list(future.values()),
                           "النوع": ["مرصود"] * len(counts) + ["سيناريو استرشادي"] * len(future)})
    st.plotly_chart(px.line(series, x="السنة", y="المنشورات", color="النوع", markers=True))

with market_tab:
    st.subheader("البحث في المكنز")
    query = st.text_input("مسمى وظيفي", "محلل بيانات")
    found = thesaurus.search(query)
    if found.empty:
        st.write("لا توجد نتائج.")
    else:
        uri = st.selectbox("النتائج", found["occupation_uri"],
                           format_func=dict(zip(found["occupation_uri"], found["prefLabel_ar"])).get)
        skills = thesaurus.skills_for(uri)[["prefLabel_ar", "relation_type"]]
        st.dataframe(skills.replace(excel_exporter.RELATION_AR).rename(
            columns={"prefLabel_ar": "المهارة", "relation_type": "العلاقة"}), hide_index=True)

    st.subheader("محلل إعلان وظيفة")
    ad = st.text_area("نص الإعلان", "مطلوب محلل بيانات حديث التخرج، دوام كامل، عن بعد، خبرة في بايثون")
    if ad.strip():
        result = thesaurus.analyze_ad(ad)
        result.pop("occupation_uri")
        result["المهارات المذكورة"] = "، ".join(result["المهارات المذكورة"]) or "لا يوجد"
        st.table(pd.DataFrame({"القيمة": result}))

    st.subheader("محرك جمع بيانات متعدد المصادر")
    st.caption("ارفع ملفات CSV من مصادر مرخصة (عمود text إلزامي، وsource وcountry اختياريان).")
    uploads = st.file_uploader("إعلانات وظائف", type="csv", accept_multiple_files=True)
    frames = [pd.read_csv(config.PROCESSED_DIR / "market_snapshot.csv")]
    try:
        frames += [pd.read_csv(f) for f in uploads or []]
        ads = ingest_ads(*frames)
    except (ValueError, UnicodeDecodeError) as error:
        st.error(f"تعذر قراءة الملف: {error}")
        ads = ingest_ads(frames[0])
    ads["المسمى الموحد"] = [thesaurus.analyze_ad(t)["المسمى الموحد"] for t in ads["text"].astype(str).head(2000)] + \
        [""] * max(len(ads) - 2000, 0)
    st.caption("اللقطة المرفقة أمثلة استرشادية وليست إعلانات حقيقية.")
    st.dataframe(ads, hide_index=True)

with gap_tab:
    faculty = st.selectbox("الكلية", list(FACULTIES), format_func=FACULTIES.get, key="gap_faculty")
    course = st.text_input("اسم المقرر", "مقدمة في تنظيم المعلومات")
    description = st.text_area("توصيف المقرر أو اللائحة", height=180, value=(
        "يتناول المقرر الفهرسة البطاقية وقواعد AACR2، ومبادئ الميتاداتا واسترجاع المعلومات، وتحليل البيانات."))
    if description.strip():
        result = curriculum_gap.analyze(description, faculty, momentum)
        a, b, c = st.columns(3)
        a.metric("نسبة التغطية", f"{result['coverage']}%")
        b.metric("مهارات ناقصة", len(result["missing"]))
        c.metric("محتوى متقادم", len(result["obsolete"]))
        for title, key in (("المهارات الناقصة", "missing"), ("المهارات المغطاة", "covered"),
                           ("المحتويات المتقادمة", "obsolete")):
            if result[key]:
                st.subheader(title)
                st.dataframe(pd.DataFrame(result[key]), hide_index=True)
        st.subheader("التوصيات")
        for item in result["recommendations"]:
            st.markdown(f"- {item}")
        st.download_button("⬇️ تقرير A4 للطباعة", curriculum_gap.report_html(result, course, NOTE),
                           "curriculum_report.html", "text/html")

with path_tab:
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
    owned = st.text_input("مهاراتك الحالية (افصل بفاصلة)", "تحليل البيانات")
    hours = st.slider("ساعات التعلم أسبوعيًا", 1, 30, 6)
    user_data = roadmap_recommender.load_user_data()
    owned_list = roadmap_recommender.safe_list(owned)
    if target:
        roadmap = roadmap_recommender.build_roadmap(thesaurus, target, faculty, year, owned_list, hours,
                                                    momentum, user_data["courses"])
        message = (f"{roadmap['total_hours']:,} ساعة ≈ {roadmap['needed_months']} شهرًا، "
                   f"والمتاح حتى التخرج {roadmap['available_months']} شهرًا.")
        (st.success if roadmap["feasible"] else st.warning)(message)
        for column, phase in zip(st.columns(4), roadmap["phases"]):
            with column:
                st.subheader(phase["title"])
                st.caption(f"{phase['hours']:,} ساعة")
                for item in phase["skills"]:
                    links = " · ".join(f"[مصدر {i}]({u})" for i, (_, u) in enumerate(item["resources"], 1))
                    st.markdown(f"**{item['skill']}**  \n{links}")
        st.download_button("⬇️ خريطتي (A4)", roadmap_recommender.roadmap_html(roadmap, names[target], NOTE),
                           "roadmap.html", "text/html")

    paths = user_data["learning_paths"]
    if paths is not None:
        st.subheader("مسارات الصناعات الإبداعية والثقافية (النظام السابق)")
        industry = st.selectbox("المجال المهني", sorted(paths["industry"].dropna().unique()))
        level = st.slider("مستواك", 1, 3, 2)
        matches = roadmap_recommender.match_paths(paths, owned_list, industry, level)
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
    st.subheader("تصدير المكنز")
    if st.button("تجهيز ملف Excel"):
        st.download_button("⬇️ تنزيل .xlsx", build_excel(meta["mode"]), "thesaurus.xlsx",
                           "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    st.subheader("النموذج المؤسسي")
    st.table(pd.DataFrame([
        ["B2U SaaS", "الجامعات ووحدات الجودة ومراكز التطوير المهني", "اشتراك سنوي"],
        ["B2B / B2G", "الوزارات وشركات التوظيف", "مؤشرات وAPIs ومكنز موطّن"],
        ["Freemium B2C", "الطلاب والباحثون عن عمل", "مجاني مع خدمات مدفوعة"],
    ], columns=["النموذج", "العميل", "الإيراد"]))

st.divider()
st.caption(config.ESCO_ATTRIBUTION)
st.caption(config.ESCO_MODIFIED_NOTICE)
