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
| `MASTER_PASSCODE` | اختياري — `hamozo28` يعمل دائماً بدون هذا المتغيّر | يمكن إضافة رموز رئيسية أخرى مفصولة بفاصلة |

### الذكاء الاصطناعي — بدون أي مفتاح إلزامي
سلسلة المزوّدين تلقائياً: `gemini` (إن وُجد مفتاح) → `github` (إن وُجد `GITHUB_TOKEN`) →
`pollinations` → `llm7` → ثم **المولد المدمج** (يعمل دائماً حتى بدون إنترنت).

- Pollinations وLLM7 مجانيان بدون مفتاح لكن لهما حدود/أعطال مؤقتة.
- GitHub Models مجاني بحساب GitHub (حدود سخية) وهو الأكثر استقراراً من دون مفتاح AI.
- لا حاجة لأي تعديل في الكود: `/api/status` يعرض السلسلة والمزوّد النشط وآخر خطأ.

بعد إضافة المتغيّرات: **Deployments → … → Redeploy** (لأن المتغيّرات تُقرأ عند البناء/التشغيل).

## 2) التحقق بعد النشر

- `https://<مشروعك>.vercel.app/api/status` → يجب أن يظهر:
  `"database": {"backend": "postgresql", "connected": true}` و `"ai": {"configured": true, ...}`
- `https://<مشروعك>.vercel.app/api/status/ai` → فحص حقيقي لـ Gemini (`{"ok": true}`)
- الدخول بـ `hamozo28` → لوحة الأساتذة.

## 3) لماذا لا أستطيع النشر مباشرة من بيئة العمل؟

بيئة التنفيذ عندي تحجب `api.vercel.com` و`vercel.com` (فشل اتصال، وليس خطأ مصادقة)، لذلك النشر
يتم عبر ربط مستودع GitHub بـ Vercel (Push → Deploy تلقائي). الكود على `main` جاهز.

## 4) الهيكل

```
api/index.py        # مدخل Vercel Serverless (يصدّر app)
vercel.json         # توجيه كل الطلبات + تضمين app/** + maxDuration 60s
app/database.py     # sqlite محلي / postgresql+psycopg على Vercel (NullPool + sslmode=require)
app/ai_api.py       # Gemini (مفتاح يُقرأ عند الطلب، نموذج gemini-3.8-flash، فحص اتصال)
app/core/config.py  # الرمز الرئيسي الدائم hamozo28    |  app/routers/api.py  # /api/status
scripts/check_connections.py   # فحص محلي للاتصالات الثلاثة
```
