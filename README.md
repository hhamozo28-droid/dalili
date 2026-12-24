# 🎓 dalili

**تطبيق تعليمي للأساتذة — التكوين المهني**

**📱💻 تطبيق ويب + تطبيق هاتف (PWA) + برنامج حاسوب (ملف تنفيذي واحد)** — كلها من الكود نفسه

> تقنية FastAPI (Python) + ذكاء اصطناعي (Gemini / مزوّدات مجانية بدون مفتاح / مولد مدمج)  
> واجهة عربية RTL متجاوبة — تعمل على الكمبيوتر والهاتف  
> دليل البناء (هاتف + حاسوب): [BUILD.md](BUILD.md) — دليل النشر: [DEPLOY.md](DEPLOY.md)

---

## ✨ الميزات

### ⚡ توليد المحتوى بالذكاء الاصطناعي
- الأستاذ **يختار**: دليل أو درس
- الأستاذ **يُدخل فقط**: التخصص + المادة
- الذكاء الاصطناعي **يولّد**: العنوان + المحتوى كاملاً
- المحتوى يُخزن في قاعدة البيانات ويُعرض للأساتذة

### 🔐 نظام الدخول الآمن
- التطبيق **للأساتذة فقط** (لا حسابات للطلاب)
- **رمز دخول مرة واحدة** — كل رمز يُستخدم مرة واحدة فقط
- صاحب الرمز الرئيسي (المضبوط في `MASTER_PASSCODE`) وحده يمكنه إنشاء رموز جديدة للأساتذة الآخرين

### 📁 مجلدات المحتوى
- **مجلد الدليل** — جميع أدلة المتربص المُولَّدة (كل دليل يخص مادة في تخصص)
- **مجلد الدروس** — جميع دروس التكوين المهني المُولَّدة (كل درس يخص مادة في تخصص)
- المادة فريدة **داخل تخصصها**: «ضبط المحرك» في الميكانيك ≠ «ضبط المحرك» في تخصص آخر

### ✎️ تعديل وحذف المحتوى
- تعديل العناوين والمحتوى
- حذف محتوى غير مطلوب (مع تأكيد)

### 📊 إحصائيات
- عرض إجمالي الأدلة والدروس في اللوحة

### 📱💻 تطبيق هاتف وحاسوب
- **PWA**: تثبيت على الهاتف (Android/iPhone) والحاسوب مباشرة من المتصفح (زر «📲 تثبيت التطبيق»)
- **Service Worker**: الصفحات التي زرتها تبقى متاحة بدون إنترنت + صفحة تنبيه عند الانقطاع
- **برنامج حاسوب**: نافذة أصلية عبر `desktop.py` + ملف تنفيذي واحد عبر `scripts/build_desktop.py`
- **بناء تلقائي**: `.github/workflows/build-desktop.yml` يبني نسخ Windows/Linux/macOS في GitHub Actions
- **🖨️ طباعة / حفظ PDF** لأي دليل أو درس (تنسيق طباعة خاص)

## 🤖 الذكاء الاصطناعي

يستخدم **Google Gemini** (مجاناً) لتوليد محتوى تعليمي عالي الجودة.

### للحصول على API Key مجاني:
1. اذهب إلى [https://aistudio.google.com/app/apikey](https://aistudio.google.com/app/apikey)
2. انقر **"Create API Key"**
3. انسخ المفتاح

### التوصيل:
1. افتح ملف `.env`
2. أدخل المفتاح:
   ```
   GEMINI_API_KEY=XXXXXXXXXXXXXXXXXXXX
   ```
3. أعد تشغيل التطبيق

> إذا لم يكن المفتاح مضبوطاً، يستخدم المولد المدمج

## 🔌 الاتصالات الثلاثة (Gemini + Neon + Vercel)

### 1) Google Gemini (مجاني)

1. اذهب إلى [https://aistudio.google.com/app/apikey](https://aistudio.google.com/app/apikey)
2. **Create API Key** ← انسخ المفتاح (يبدأ بـ `AIza...`)
3. محلياً: ضعه في `.env` ← `GEMINI_API_KEY=AIza...`
   على Vercel: **Project → Settings → Environment Variables** ← أضف `GEMINI_API_KEY`
4. النموذج الافتراضي `gemini-3.8-flash` (يمكن تغييره بـ `GEMINI_MODEL`)

> إذا لم يكن المفتاح مضبوطاً، يستعمل التطبيق المولد المدمج (بدون AI) — والفحص يعرض ذلك.

### 2) قاعدة البيانات Neon / PostgreSQL

1. أنشئ مشروعاً مجانياً على [https://neon.tech](https://neon.tech)
2. انسخ رابط الاتصال (Connection string) — يُفضّل رابط **Pooled** (يحتوي `-pooler`)
   مثال: `postgresql://user:pass@ep-xxx-pooler.eu-central-1.aws.neon.tech/dalili?sslmode=require`
3. محلياً: `DATABASE_URL=...` في `.env` | على Vercel: أضف `DATABASE_URL` في Environment Variables
4. التطبيق يحوّل الرابط تلقائياً إلى `postgresql+psycopg://` ويضيف `sslmode=require`، ويستعمل `NullPool` على Serverless.
   الجداول تُنشأ تلقائياً عند أول تشغيل (`init_db` + `run_migrations`).

### 3) النشر على Vercel

- Vercel يدعم FastAPI أصلياً: نقطة الدخول `app/main.py` (`app = create_app()`)، و`vercel.json` يضمّن `app/**` ويحدّد `maxDuration: 60`؛ لا حاجة إلى `rewrites`.
- من لوحة Vercel: **Add New → Project → استورد مستودع GitHub** ثم أضف متغيرات البيئة:
  `GEMINI_API_KEY`، `DATABASE_URL`، `SECRET_KEY` (قيمة عشوائية طويلة)، و**`MASTER_PASSCODE` (إلزامي للدخول كمالك)**.
- المدة القصوى للدالة 60 ثانية (`maxDuration`)، وهي كافية لتوليد المحتوى.

### سلسلة الذكاء الاصطناعي وحارس الجودة

الترتيب تلقائي: `gemini` (إن وُجد `GEMINI_API_KEY`) ← `github models` (إن وُجد `GITHUB_TOKEN`) ←
`pollinations` ← `llm7` ← **المولد المدمج** (يعمل دائماً حتى بدون إنترنت).

إذا أعاد مزوّد مجاني محتوى مقطوعاً (حدّ الرموز)، يرفضه **حارس الجودة** في `app/ai_generator.py`
ويعود إلى المولد المدمج الكامل، فلا يُخزَّن للأستاذ محتوى ناقص. السبب يظهر في `/api/status`
تحت `ai.last_fallback`.

### فحص الاتصالات

```bash
python scripts/check_connections.py      # يفحص القاعدة + Gemini + الإعدادات (محلياً)
python scripts/check_live.py https://<project>.vercel.app   # فحص رابط منشور وتشخيص أعطاله
```

أو بعد التشغيل: `GET /api/status` (حالة عامة) و`GET /api/status/ai` (فحص حقيقي لـ Gemini).

### 🔑 الرمز الرئيسي الدائم

**لا يوجد أي رمز مضمّن في الكود.** الرموز الرئيسية تُقرأ من متغيّرات البيئة `MASTER_PASSCODE` (مفصولة بفاصلة) و`INITIAL_PASSCODE`. اضبطها محلياً في `.env` وعلى Vercel في Environment Variables. ومن يستطيع إنشاء رموز جديدة يُحدَّد بـ `OWNER_PASSCODE` (افتراضياً: كل الرموز الرئيسية).

---

## 🚀 التشغيل

```bash
# 1. تثبيت المتطلبات
pip install -r requirements.txt

# 2. إعداد API Key (اختياري)
cp .env.example .env

# 3. إنشاء رموز دخول أولية (اختياري)
python -m app.seed

# 4. تشغيل التطبيق
python run.py
```

ثم افتح http://localhost:8000

### 📱 كتطبيق هاتف (PWA)
افتح رابط التطبيق على الهاتف ← زر «📲 تثبيت التطبيق» (أو: المشاركة ← إضافة إلى الشاشة الرئيسية).

### 💻 كبرنامج حاسوب
```bash
pip install -r requirements-desktop.txt   # pywebview + pyinstaller
python desktop.py                         # نافذة أصلية
python scripts/build_desktop.py           # ملف تنفيذي واحد: dist/dalili(.exe)
```
تفاصيل كاملة: [BUILD.md](BUILD.md)

### 🧪 الاختبارات
```bash
pip install -r requirements-dev.txt
FREE_AI_ENABLED=0 pytest -q      # الدخول، الرموز لمرة واحدة، التوليد، التعديل، الحذف، PWA
```

## 📁 الهيكل

```
dalili/
├── app/
│   ├── main.py          # مصنع التطبيق (create_app + middleware) + ضمّ المسارات
│   ├── core/
│   │   ├── config.py    # المسارات + القوالب + الرموز الرئيسية (master_codes)
│   │   └── security.py  # is_logged_in / is_owner / إعادات التوجيه
│   ├── routers/         # المسارات مقسّمة حسب المجال
│   │   ├── auth.py      # /login /logout /passcode/new /passcodes
│   │   ├── web.py       # /dashboard /view/* /edit/* /delete/*
│   │   ├── generate.py  # /generate + التوليد من ملف برنامج (3 مراحل)
│   │   ├── pwa.py       # /manifest.webmanifest /sw.js /offline
│   │   └── api.py       # /api/status /api/status/ai /api/specializations
│   ├── ai_api.py        # توصيل Google Gemini + سلسلة المزوّدين
│   ├── ai_free.py       # مزوّدات مجانية بدون مفتاح (GitHub Models / Pollinations / LLM7)
│   ├── ai_generator.py  # محرك التوليد + المولد المدمج
│   ├── slugs.py         # مساعدات التخصص/المادة (فريدة داخل التخصص)
│   ├── models.py        # نماذج البيانات (تخصص → مادة → أدلة + دروس)
│   ├── database.py      # SQLite محلي/مكتبي أو PostgreSQL (Neon)
│   ├── file_parser.py   # قراءة ملفات PDF/DOCX/TXT المرفوعة
│   ├── session_mw.py    # جلسات تتكيّف مع HTTP/HTTPS
│   ├── seed.py          # رموز دخول تجريبية
│   ├── templates/       # صفحات عربية RTL (+ offline.html)
│   └── static/          # CSS / JS / manifest.webmanifest / sw.js / icons
├── desktop.py           # تشغيل كبرنامج حاسوب (نافذة أصلية)
├── scripts/
│   ├── build_desktop.py # تجميع ملف تنفيذي (PyInstaller)
│   ├── make_icons.py    # توليد الأيقونات (PWA + favicon)
│   └── check_connections.py
├── tests/               # اختبارات pytest
├── docs/
│   ├── ARCHITECTURE.md  # تنظيم المستودع والطبقات وقرارات التقنية
│   ├── PACKAGING.md     # تغليف الحاسوب والهاتف + تحسينات الأداء
│   └── ROADMAP.md       # خارطة الطريق والمهام
├── mobile/              # تغليف الهاتف (Capacitor 7) — يغلّف PWA المنشور
├── .github/workflows/   # ci.yml (فحص + اختبارات) + build-desktop.yml (Windows/Linux/macOS)
├── data/dalili.db       # (محلي) — في نسخة الحاسوب: مجلد بيانات المستخدم
├── requirements.txt / requirements-desktop.txt / requirements-dev.txt
├── pyproject.toml       # الحِزم + إعدادات ruff / pytest (متوافق مع uv)
├── Makefile             # install / run / test / lint / build-desktop
├── BUILD.md / DEPLOY.md
└── run.py
```

> 🏗️ **تنظيم المستودع وقرارات المعمارية**: انظر [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
> و[خارطة الطريق](docs/ROADMAP.md). أوامر مختصرة: `make run` · `make test` · `make lint` · `make build-desktop`.

## 🔐 الأمان والأداء

- **لا أسرار في الكود**: `MASTER_PASSCODE` و`OWNER_PASSCODE` و`SECRET_KEY` تُقرأ من متغيّرات البيئة فقط
  (اختبار `tests/test_security_config.py` يمنع إعادة أي رمز/مفتاح إلى الكود).
- **الأداء**: ضغط gzip، تخزين مؤقّت للأصول (7 أيام)، فهارس قاعدة البيانات، `joinedload/selectinload`،
  وتخزين مؤقّت قصير لقائمة التخصصات (`API_CACHE_TTL`).
- تفاصيل التغليف والأداء: [docs/PACKAGING.md](docs/PACKAGING.md)

## 🛠 التقنيات

| الجزء | التقنية |
|--------|----------|
| الخادم | FastAPI + Uvicorn |
| الذكاء الاصطناعي | Gemini / GitHub Models / Pollinations / LLM7 / مولد مدمج |
| الواجهة | HTML/CSS/JS (Jinja2) — RTL عربي متجاوب |
| قاعدة البيانات | SQLite (محلي/مكتبي) أو PostgreSQL/Neon (Vercel) |
| تطبيق الهاتف | PWA (manifest + Service Worker + أيقونات) |
| تطبيق الحاسوب | pywebview + PyInstaller (ملف تنفيذي واحد) |
| الجلسات | SessionMiddleware (متكيّف HTTP/HTTPS) |

---

dalili © 2026 — تطبيق للأساتذة — التكوين المهني
