# نَواة — استشراف سوق العمل ومواءمة المناهج (MVP)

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
| `data/raw/` | `occupations_ar.csv`، `skills_ar.csv`، `occupationSkillRelations_ar.csv` (و`occupations_en.csv` اختياري)، ثم `python prep_esco.py` |
| `data/user/` | `learning_paths.csv`، `courses.csv`، `resources.csv` من النظام السابق، و`patents.csv` اختياري (`domain_id,year,count`) |
| `data/processed/` | ملفات خفيفة يقرأها التطبيق |

`data/raw` و`data/user` مستبعدان من Git.

## أعمدة ملفات `data/user/` (UTF-8، أسماء الأعمدة حرفيًا)
| الملف | الأعمدة | ملاحظات |
|---|---|---|
| `learning_paths.csv` | `path_id,industry,skills,difficulty` | `skills`: `['مهارة','مهارة']` أو مفصولة بفواصل داخل علامتي اقتباس. `difficulty`: 1 أو 2 أو 3 |
| `courses.csv` | `course_name,related_skill,course_url` | الرابط يبدأ بـ `http://` أو `https://` |
| `resources.csv` | `path_id,resource` | `path_id` مطابق لملف المسارات |
| `patents.csv` | `domain_id,year,count` | السنوات 2021 إلى 2025 على الأقل لكل مجال. قيم `domain_id`: `genai, agents, data, cyber, heritage, kg, fintech, sustain, iot, health, agtech, edtech, quality, web` |

## الواجهة
التنسيق في `assets/style.css`، ومكوّنات HTML والرسوم في `ui.py`. خط Cairo من Google Fonts، وبدون إنترنت يُستخدم Segoe UI أو Tahoma.

## حدود النموذج الحالي (اذكرها بصراحة أمام اللجنة)
- `foresight_cache.json` المرفق **بيانات استرشادية** وليست من OpenAlex. للبيانات الحقيقية أوقف «وضع العرض الآمن» مع اتصال بالإنترنت؛ تُحفظ النتيجة في الكاش. يُفضّل مفتاح مجاني في `OPENALEX_API_KEY`.
- المكنز في وضع `--demo-seed` عينة صغيرة مكتوبة يدويًا.
- إعلانات الوظائف المرفقة أمثلة، والاستيراد الفعلي عبر CSV من مصادر مرخصة.
- براءات الاختراع لا تأتي من OpenAlex.
- معادلات الزخم والتصنيف اجتهاد أولي يحتاج تحققًا بأثر رجعي (مثلًا: التنبؤ من بيانات حتى 2021 ومقارنته بالواقع).
- فاحص المناهج يطابق الكلمات المفتاحية في `engine/catalog.py`، ولا يفهم المعنى.

## النشر
Streamlit Community Cloud: اختر `app.py`. تُبنى البيانات تلقائيًا عند أول تشغيل. لرفع ملفات ESCO المعالجة انسخها إلى المستودع (`git add -f data/processed/*`).

## وضع المشرف
مفتاح الاتصال المباشر، وقائمة البراند، ورفع CSV، وتصدير Excel للمكنز تظهر للمشرف فقط. اضبط كلمة المرور في أسرار Streamlit (على Cloud: ‏App settings ← Secrets، ومحليًا: `.streamlit/secrets.toml` المستبعد من git):

```toml
ADMIN_PASSWORD = "ضع-كلمة-مرور-قوية"
```

بدون هذا المفتاح يبقى الجميع زوارًا. لا يوجد حد لمحاولات الدخول، فاختر كلمة مرور طويلة.

## الخطوات التالية
بيانات حقيقية، وتحقق من دقة الاستشراف، ومطابقة دلالية بالـ embeddings، وحسابات للمستخدمين والمؤسسات.

## الإسناد القانوني
This service uses the ESCO classification of the European Commission.

هذه نسخة معدّلة وموطّنة من ESCO v1.2.1.
