# 🎓 dalili

**تطبيق تعليمي للأساتذة — التكوين المهني**

> تقنية FastAPI + Google Gemini AI  
> واجهة عربية RTL متجاوبة — تعمل على الكمبيوتر والهاتف

---

## ✨ الميزات

### ⚡ توليد المحتوى بالذكاء الاصطناعي
- الأستاذ **يختار**: دليل أو درس
- الأستاذ **يُدخل فقط**: التخصص + المادة
- الذكاء الاصطناعي **يولّد**: العنوان + المحتوى كاملاً
- المحتوى يُخزن في قاعدة البيانات ويُعرض للأساتذة

### 🔐 نظام الدخول الآمن
- **رمز دخول مرة واحدة** — كل رمز يُستخدم مرة واحدة فقط
- الأساتذة المسجّلون يمكنهم إنشاء رموز جديدة للآخرين

### 📁 مجلدات المحتوى
- **مجلد الدليلي** — جميع الأدلة المُولَّدة
- **مجلد دروسي** — جميع الدروس المُولَّدة

### ✎️ تعديل وحذف المحتوى
- تعديل العناوين والمحتوى
- حذف محتوى غير مطلوب (مع تأكيد)

### 📊 إحصائيات
- عرض إجمالي الأدلة والدروس في اللوحة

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

- الملف `api/index.py` هو مدخل Serverless (يصدّر `app`) و`vercel.json` يوجّه كل الطلبات إليه ويضمّن `app/**` (القوالب + static).
- من لوحة Vercel: **Add New → Project → استورد مستودع GitHub** ثم أضف متغيرات البيئة:
  `GEMINI_API_KEY`، `DATABASE_URL`، `SECRET_KEY` (قيمة عشوائية طويلة)، و(اختياري) `MASTER_PASSCODE`.
- المدة القصوى للدالة 60 ثانية (`maxDuration`)، وهي كافية لتوليد المحتوى.

### فحص الاتصالات

```bash
python scripts/check_connections.py      # يفحص القاعدة + Gemini + الإعدادات
```

أو بعد التشغيل: `GET /api/status` (حالة عامة) و`GET /api/status/ai` (فحص حقيقي لـ Gemini).

### 🔑 الرمز الرئيسي الدائم

الرمز **`hamozo28`** مضمّن في الكود ويعمل دائماً ولا يُستهلك. يمكن إضافة رموز رئيسية أخرى عبر `MASTER_PASSCODE` (مفصولة بفاصلة).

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

## 📁 الهيكل

```
dalili/
├── app/
│   ├── main.py          # تطبيق FastAPI + auth
│   ├── ai_api.py        # توصيل Google Gemini
│   ├── ai_generator.py  # محرك التوليد
│   ├── models.py        # نماذج البيانات
│   ├── database.py      # اتصال SQLite
│   ├── seed.py          # رموز دخول تجريبية
│   ├── templates/       # صفحات عربية RTL
│   └── static/          # CSS / JS
├── data/dalili.db
├── .env                 # API Key (لا يُنشر)
├── .env.example
├── requirements.txt
└── run.py
```

## 🛠 التقنيات

| الجزء | التقنية |
|--------|----------|
| الخادم | FastAPI + Uvicorn |
| الذكاء الاصطناعي | Google Gemini (مجاني) |
| الواجهة | HTML/CSS/JS (Jinja2) |
| قاعدة البيانات | SQLite + SQLAlchemy |
| التصميم | RTL عربي متجاوب |
| الجلسات | SessionMiddleware |

---

dalili © 2026 — تطبيق للأساتذة — التكوين المهني
