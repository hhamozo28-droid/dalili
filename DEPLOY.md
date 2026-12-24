# دليل النشر والاتصالات — dalili

> الكود جاهز على GitHub (`main`). المتبقّي: إدخال متغيّرات البيئة في Vercel (٣ دقائق).

## 1) متغيّرات البيئة على Vercel

من لوحة Vercel: **Project → Settings → Environment Variables** ← أضف:

| الاسم | القيمة | ملاحظات |
| --- | --- | --- |
| `DATABASE_URL` | رابط **Neon Pooled** (يحتوي `-pooler`) | من لوحة Neon → Connection string → Pooled |
| `GITHUB_TOKEN` | توكن GitHub (اختياري لكن مُستحسن) | يفعّل **GitHub Models** — ذكاء اصطناعي مجاني بدون مفتاح AI |
| `GEMINI_API_KEY` | مفتاح مجاني من [aistudio.google.com](https://aistudio.google.com/app/apikey) | اختياري تماماً |
| `SECRET_KEY` | سلسلة عشوائية طويلة | مثال: `python -c "import secrets;print(secrets.token_urlsafe(32))"` |
| `MASTER_PASSCODE` | **إلزامي** — رمزك الرئيسي الدائم (مفصول بفاصلة إن أردت أكثر من رمز) | لا يوجد أي رمز مضمّن في الكود |
| `OWNER_PASSCODE` | اختياري | يحدّد من يستطيع إنشاء رموز جديدة (افتراضياً: كل الرموز الرئيسية) |
| `LOGIN_MAX_ATTEMPTS` | اختياري (افتراضي 10) | عدد محاولات الدخول الفاشلة قبل الحجب المؤقّت لكل IP |
| `LOGIN_BLOCK_SECONDS` | اختياري (افتراضي 300) | مدة الحجب بالثواني بعد تجاوز الحدّ |

### الذكاء الاصطناعي — بدون أي مفتاح إلزامي
سلسلة المزوّدين تلقائياً: `gemini` (إن وُجد مفتاح) → `github` (إن وُجد `GITHUB_TOKEN`) →
`pollinations` → `llm7` → ثم **المولد المدمج** (يعمل دائماً حتى بدون إنترنت).

- Pollinations وLLM7 مجانيان بدون مفتاح لكن لهما حدود/أعطال مؤقتة.
- GitHub Models مجاني بحساب GitHub (حدود سخية) وهو الأكثر استقراراً من دون مفتاح AI.
- لا حاجة لأي تعديل في الكود: `/api/status` يعرض السلسلة والمزوّد النشط وآخر خطأ.

بعد إضافة المتغيّرات: **Deployments → … → Redeploy** (لأن المتغيّرات تُقرأ عند البناء/التشغيل).

بديل آلي (يضبط كل المتغيّرات مرّة واحدة من ملف `.env` المحلي):

```
export VERCEL_TOKEN=...                    # من https://vercel.com/account/tokens
python scripts/setup_vercel_env.py --dry-run   # معاينة فقط
python scripts/setup_vercel_env.py             # يضبط DATABASE_URL / SECRET_KEY / MASTER_PASSCODE / OWNER_PASSCODE
```

> ملاحظة: إذا كان `MASTER_PASSCODE` مضبوطاً فلا تُنشأ أي رموز تلقائية في قاعدة البيانات؛
> صاحب الرمز الرئيسي (`OWNER_PASSCODE`) وحده يولّد رموز الأساتذة من `/passcode/new`.

## 2) التحقق بعد النشر

- `https://<مشروعك>.vercel.app/api/status` → يجب أن يظهر:
  `"database": {"backend": "postgresql", "connected": true}` و `"ai": {"configured": true, ...}`
- `https://<مشروعك>.vercel.app/api/status/ai` → فحص حقيقي لـ Gemini (`{"ok": true}`)
- الدخول بالرمز الرئيسي المضبوط في `MASTER_PASSCODE` → لوحة الأساتذة.

## 3) لماذا لا أستطيع النشر مباشرة من بيئة العمل؟

بيئة التنفيذ عندي تحجب `api.vercel.com` و`vercel.com` (فشل اتصال، وليس خطأ مصادقة)، لذلك النشر
يتم عبر ربط مستودع GitHub بـ Vercel (Push → Deploy تلقائي). الكود على `main` جاهز.

## 4) الهيكل

```
app/main.py         # نقطة الدخول (app = create_app()) — Vercel يدعم FastAPI أصلياً
vercel.json         # تضمين app/** + maxDuration 60s (بلا rewrites: المسار الأصلي يصل كما هو)
app/database.py     # sqlite محلي / postgresql+psycopg على Vercel (NullPool + sslmode=require)
app/ai_api.py       # Gemini (مفتاح يُقرأ عند الطلب، نموذج gemini-3.8-flash، فحص اتصال)
app/core/config.py  # الرموز/المفاتيح من البيئة فقط    |  app/routers/api.py  # /api/status
scripts/check_connections.py   # فحص محلي للاتصالات الثلاثة
```

## 5) تشخيص «الرابط المباشر لا يعمل»

شغّل الفحص من جهازك (أو من أي بيئة تملك إنترنت):

```bash
python scripts/check_live.py https://<project>.vercel.app
```

السبب الأكثر شيوعاً وحلّه:

| العَرَض | السبب المحتمل | الحل |
| --- | --- | --- |
| `404 NOT_FOUND` (DEPLOYMENT_NOT_FOUND) | المشروع لم يُستورد أو آخر نشر فشل | Vercel → Add New → Project → استورد `hhamozo28-droid/dalili` ← Root Directory = جذر المستودع |
| `401` عند الفتح | **Deployment Protection** مفعّلة | Project → Settings → Deployment Protection → Vercel Authentication → **Disabled** ثم Redeploy |
| `500 / FUNCTION_INVOCATION_FAILED` | خطأ في الدالة | Deployments → آخر نشر → Functions / Logs (غالباً تبعية ناقصة في `requirements.txt`) |
| `504` عند التوليد فقط | تجاوز 60 ثانية (مزوّد AI بطيء) | أضف `GEMINI_API_KEY` أو `GITHUB_TOKEN`، أو `AI_PROVIDER=builtin` |
| الصفحات تعمل لكن **الدخول لا يثبت** | `SECRET_KEY` غير مضبوط / كوكي محجوب | أضف `SECRET_KEY` عشوائياً طويلاً؛ الكود يضبط `SameSite=None; Secure` تلقائياً على HTTPS |
| الأدلة تختفي بعد إعادة النشر | SQLite في `/tmp` | اضبط `DATABASE_URL` من Neon (Pooled) |
| الرابط القديم `<project>.vercel.app` يفتح نسخة قديمة | النشر تم لمشروع آخر | تحقّق من النطاق في Project → Settings → Domains |

### النشر التلقائي من GitHub (بدون فتح Vercel)

ملف `.github/workflows/deploy-vercel.yml` ينشر تلقائياً عند كل دفع إلى `main`.
أضِف مرّة واحدة في GitHub: **Settings → Secrets and variables → Actions**:

| Secret | القيمة |
| --- | --- |
| `VERCEL_TOKEN` | من https://vercel.com/account/tokens |
| `VERCEL_ORG_ID` / `VERCEL_PROJECT_ID` | اختياريان (من `.vercel/project.json`) |

إن لم يكن `VERCEL_TOKEN` مضبوطاً يتجاهل الـ workflow النشر دون فشل.

> ⚠️ بيئة التنفيذ في هذه الجلسة تحجب `api.vercel.com` (فشل اتصال)، لذلك النشر يُنفَّذ إمّا
> من GitHub Actions أعلاه، أو من جهازك: `npx vercel --prod`، أو تلقائياً عبر Git Integration في Vercel.

## 6) منطق التوليد وحارس الجودة

- الأستاذ يدخل **التخصص + المادة** ويختار **دليل** أو **درس** ← `/generate` (أو يرفع ملف برنامج ← `/generate/upload-file`).
- التوليد يمرّ بالسلسلة: `gemini` → `github models` → `pollinations` → `llm7` → **المولد المدمج**.
- **حارس الجودة** (`app/ai_generator.py`): إذا أعاد المزوّد المجاني محتوى مقطوعاً
  (دليل < 3000 حرف أو درس < 500 حرف، أو عناوين غير كافية) يُعتبر التوليد فاشلاً ويُستعمل
  المولد المدمج الكامل — فلا يظهر للأستاذ محتوى ناقص أبداً. الحدود قابلة للضبط عبر
  `AI_MIN_GUIDE_CHARS` / `AI_MIN_LESSON_CHARS`. السبب يظهر في `/api/status` تحت `ai.last_fallback`.
- المحتوى يُخزَّن في قاعدة البيانات تحت `subject_id` (مجلد «دليل المتربص» أو «الدروس»)
  ويُعرض في `/dashboard` و`/view/guide/{id}` و`/view/lesson/{id}`.
- **رمز الدخول مرة واحدة**: كل رمز عادي يُستهلك عند أول دخول ناجح (`used=True`)؛
  الرمز الرئيسي (`MASTER_PASSCODE`) دائم ولا يُستهلك، وهو وحده ينشئ رموزاً جديدة (`/passcode/new`).

## 7) الرابط المباشر (مُتحقَّق منه)

**https://dalili-hamozo28.vercel.app** — التطبيق يعمل مباشرةً:

| المسار | النتيجة |
| --- | --- |
| `/login` | 200 (صفحة الدخول العربية RTL) |
| `POST /login` بالرمز الرئيسي (`MASTER_PASSCODE`) | 302 → `/dashboard` |
| `/dashboard` | 200 مع «مجلد الدليل» و«مجلد الدروس» |
| `/manifest.webmanifest` · `/sw.js` · `/static/*` | 200 (PWA كامل) |
| `/api/status` | `{"database":{"backend":"postgresql","connected":true},"ai":{"provider":"gemini",...}}` |

### سبب العطل السابق وإصلاحه

كان `vercel.json` يوجّه كل الطلبات بـ `rewrites` إلى `/api/index`، وهذا **يُلغي المسار الأصلي**
(تصل كل الطلبات إلى FastAPI بالمسار `/api/index`)، فكانت النتيجة 404 لكل الصفحات.
الحل: Vercel يدعم **FastAPI أصلياً**؛ نُصدّر `app` من `app/main.py` (وهو ما يفعله المشروع)،
ونضع نقطة الدخول في `pyproject.toml`:

```toml
[tool.vercel]
entrypoint = "app.main:app"
```

مع `vercel.json` بسيط يضمّن `app/**` ويحدّد `maxDuration: 60` — **بلا rewrites**، فيصل
كل مسار إلى FastAPI كما هو. (حُذف `api/index.py` القديم ولم تعد الحماية `ssoProtection` مفعّلة.)

### النشر التلقائي

`.github/workflows/deploy-vercel.yml` ينشر عند كل دفع إلى `main` باستعمال السرّ
`VERCEL_TOKEN` المضبوط في GitHub → Settings → Secrets and variables → Actions.
