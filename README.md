# نَواة v2 — استشراف سوق العمل ومواءمة المناهج لكل التخصصات

منصة محايدة التخصصات لجامعات مصر والعالم العربي، مبنية على ISCED-F 2013 وOpenAlex وESCO وJooble.

## الجديد في v2
- **ISCED-F 2013 بدل قائمة الكليات:** 11 مجالًا واسعًا و29 ضيقًا و80 تفصيليًا (`engine/isced.py`). يختبر `pytest` أن لكل تخصص (عدا البرامج العامة 00) مهارتين تخصصيتين على الأقل ومهنة.
- **36 مجال استشراف و71 مهارة** في `engine/catalog.py`، مع فصل المهارات التخصصية عن الأفقية في النتائج.
- **نطاقات OpenAlex:** العالم، أو العالم العربي، أو أي من 22 دولة. المجال الذي تقل منشوراته عن 30 في إحدى السنوات الخمس يُستبعد من المؤشر.
- **إعلانات Jooble** للمشرف (`engine/jooble.py`)، وتبقى في جلسته فقط.
- **اسم المؤسسة** يكتبه المستخدم فيظهر في تقاريره.
- **حجب أرقام الهواتف والبريد** في الإعلانات قبل عرضها، ولا تُخلط الأمثلة الاسترشادية بإعلانات فعلية.
- ملفات الإصدار الأول تُقرأ وتُرقّى تلقائيًا.

## التشغيل
```bash
pip install -r requirements.txt
python prep_esco.py --demo-seed
streamlit run app.py
pytest -v
```

## البيانات
| المسار | المحتوى |
|---|---|
| `data/raw/` | `occupations_ar.csv`، `skills_ar.csv`، `occupationSkillRelations_ar.csv` (واختياريًا `occupations_en.csv`، و`broaderRelationsSkillPillar_ar.csv` لربط المعارف بـ ISCED-F)، ثم `python prep_esco.py` |
| `data/user/` | `learning_paths.csv`، `courses.csv`، `resources.csv` من النظام السابق، و`patents.csv` اختياري (`domain_id,year,count`) |
| `data/processed/` | ملفات خفيفة يقرأها التطبيق |

`data/raw` و`data/user` مستبعدان من Git.

## أعمدة ملفات `data/user/` (UTF-8، أسماء الأعمدة حرفيًا)
| الملف | الأعمدة | ملاحظات |
|---|---|---|
| `learning_paths.csv` | `path_id,industry,skills,difficulty` | `skills`: `['مهارة','مهارة']` أو مفصولة بفواصل داخل علامتي اقتباس. `difficulty`: 1 أو 2 أو 3 |
| `courses.csv` | `course_name,related_skill,course_url` | الرابط يبدأ بـ `http://` أو `https://` |
| `resources.csv` | `path_id,resource` | `path_id` مطابق لملف المسارات |
| `patents.csv` | `domain_id,year,count` | السنوات 2021 إلى 2025 على الأقل لكل مجال. قيم `domain_id` هي مفاتيح `_DOMAIN_ROWS` في `engine/catalog.py` |

## الواجهة
التنسيق في `assets/style.css`، ومكوّنات HTML والرسوم في `ui.py`. خط Cairo من Google Fonts، وبدون إنترنت يُستخدم Segoe UI أو Tahoma.

## حدود النموذج الحالي (اذكرها بصراحة أمام اللجنة)
- `foresight_cache.json` المرفق **بيانات استرشادية** وليست من OpenAlex. إيقاف «وضع العرض الآمن» يعرض بيانات حية للمشرف وحده ولا يغيّر كاش الزوار. لنشر بيانات حقيقية للزوار شغّل أمر النشر أدناه.
- التسميات العربية لمجالات ISCED-F ترجمة عمل، وربط ISCO بـ ISCED-F تقريبي ولأغراض التصفية فقط.
- المكنز في وضع `--demo-seed` عينة صغيرة مكتوبة يدويًا.
- إعلانات الوظائف المرفقة أمثلة، والاستيراد الفعلي عبر Jooble أو CSV من مصادر مرخصة. نصوص Jooble مقتطفات، فعدد مرات ذكر المهارات حد أدنى.
- براءات الاختراع لا تأتي من OpenAlex.
- معادلات الزخم والتصنيف اجتهاد أولي يحتاج تحققًا بأثر رجعي (مثلًا: التنبؤ من بيانات حتى 2021 ومقارنته بالواقع).
- فاحص المناهج يطابق الكلمات المفتاحية في `engine/catalog.py`، ولا يفهم المعنى.

## النشر
Streamlit Community Cloud: اختر `app.py`. تُبنى البيانات تلقائيًا عند أول تشغيل. لرفع ملفات ESCO المعالجة انسخها إلى المستودع (`git add -f data/processed/*`).

## وضع المشرف
مفتاح الاتصال المباشر ونطاقه، وإعلانات Jooble، وقائمة البراند، ورفع CSV، وتصدير Excel للمكنز تظهر للمشرف فقط. اضبط كلمة المرور في أسرار Streamlit (على Cloud: ‏App settings ← Secrets، ومحليًا: `.streamlit/secrets.toml` المستبعد من git):

```toml
ADMIN_PASSWORD = "ضع-كلمة-مرور-قوية"
OPENALEX_API_KEY = "..."      # مفتاح مجاني من openalex.org/settings/api
JOOBLE_API_KEY_EG = "..."     # مفتاح لكل دولة من نطاقها، ويُستدعى عبر eg.jooble.org
JOOBLE_API_KEY = "..."        # اختياري: مفتاح عام عبر jooble.org لبقية الدول
```

### نشر بيانات OpenAlex للزوار
```bash
OPENALEX_API_KEY=... python prep_esco.py --refresh-foresight --scope arab   # أو world أو EG أو SA ...
```
يكتب الأمر `data/processed/foresight_cache.json` عند نجاح كل الطلبات فقط، ثم ارفعه إلى المستودع. خطة Jooble المجانية 100 طلب يوميًا للمفتاح.

بدون `ADMIN_PASSWORD` يبقى الجميع زوارًا. لا يوجد حد لمحاولات الدخول، فاختر كلمة مرور طويلة.

## الخطوات التالية
بيانات حقيقية، وتحقق من دقة الاستشراف، ومطابقة دلالية بالـ embeddings، وحسابات للمستخدمين والمؤسسات.

## الإسناد القانوني
العينة التجريبية (`--demo-seed`) ليست من ESCO ولا تُنسب إليها في أي مخرج. النص التالي يظهر تلقائيًا فقط عند معالجة ملفات ESCO الرسمية:

This service uses the ESCO classification of the European Commission.

هذه نسخة معدّلة وموطّنة من ESCO v1.2.1.
