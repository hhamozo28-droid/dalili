# 🏗️ تنظيم المستودع — dalili

> مرجع معمارية المشروع: كيف نُنظّم الكود، وأين نضيف كل شيء جديد، وكيف نبني
> **برنامج حاسوب** و **تطبيق هاتف** من نفس الكود.

---

## 1. المبدأ الأساسي: نواة واحدة + عدّة أغلفة

المشروع **مصدر واحد للحقيقة** (Single Source of Truth):

```
                    ┌───────────────────────────────┐
                    │   app/  (نواة FastAPI واحدة)   │
                    │   منطق + قاعدة بيانات + قوالب  │
                    └───────────────┬───────────────┘
          ┌───────────────┬─────────┼─────────┬───────────────┐
          ▼               ▼         ▼         ▼               ▼
      🌐 ويب         📱 PWA      💻 حاسوب    ☁️ Vercel      🧪 اختبارات
   (المتصفح)      (manifest+   (desktop.py  (api/index.py  (tests/)
                   sw.js)       + PyInstaller) Serverless)
```

لا نُعيد كتابة المنطق لأي غلاف: كل الأغلفة تستهلك **نفس** تطبيق FastAPI.

- **الهاتف**: PWA من نفس الصفحات (تثبيت من المتصفح) — ثم تغليف Capacitor/TWA للنشر في المتاجر إن لزم.
- **الحاسوب**: نافذة أصلية (pywebview) تُشغّل نفس الخادم محلياً + ملف تنفيذي واحد (PyInstaller).
- **الويب**: النشر على Vercel عبر `api/index.py` + قاعدة Neon/PostgreSQL.

---

## 2. القسمان (مجالا المحتوى)

نموذج البيانات واحد وواضح: **تخصص → مادة → (دليل + درس)**

| القسم | الجدول | المعنى |
| --- | --- | --- |
| **دليل المتربص** | `guides` | دليل كامل لمادة داخل تخصص |
| **دروس التكوين المهني** | `lessons` | درس لمادة داخل تخصص |

قواعد ثابتة (مغطّاة بالاختبارات):

- التخصص **فريد بالاسم** (بعد التطبيع).
- المادة **فريدة داخل تخصصها فقط**: «ضبط المحرك» في الميكانيك ≠ «ضبط المحرك» في تخصص آخر.
- كل دليل/درس مرتبط بـ `subject_id` واحد؛ حذف المادة يحذف محتواها (`cascade`).
- الوصول لجميع الصفحات يتطلب رمز دخول (رموز مرة واحدة + رمز رئيسي دائم `hamozo28`).

---

## 3. طبقات الكود (وأين تضع ملفاً جديداً)

| الطبقة | المجلد | المسؤولية | أمثلة |
| --- | --- | --- | --- |
| **النواة** | `app/core/` | إعدادات، مسارات، قوالب، جلسات، صلاحيات | `config.py` (`master_codes`، `templates`)، `security.py` |
| **المسارات** | `app/routers/` | نقاط النهاية HTTP فقط (رفيعة، بلا منطق ثقيل) | `auth.py`، `web.py`، `generate.py`، `pwa.py`، `api.py` |
| **النماذج** | `app/models.py` | جداول ORM (`Specialization → Subject → Guide/Lesson`) | + `Passcode`، `ExtractedProgram` |
| **الخدمات** | `app/ai_*.py`, `app/slugs.py`, `app/file_parser.py` | منطق التوليد، مزوّدو AI، التطبيع، تحليل الملفات | `generate_guide_ex()` |
| **البيانات** | `app/database.py`, `app/session_mw.py` | الاتصال (SQLite/PostgreSQL)، الترحيلات، الجلسات | `data_dir()`، `run_migrations()` |
| **الواجهة** | `app/templates/`, `app/static/` | صفحات Jinja2 عربية RTL + CSS/JS + PWA | `dashboard.html`، `sw.js` |
| **الأغلفة** | `desktop.py`, `scripts/build_desktop.py`, `api/index.py` | تغليف سطح المكتب / Vercel | — |
| **الاختبارات** | `tests/` | pytest + TestClient على قاعدة مؤقتة | `test_app.py` |
| **الوثائق** | `docs/` + `README/BUILD/DEPLOY` | المعمارية، البناء، النشر | هذا الملف |

### قاعدة الإضافة السريعة

- صفحة/زر جديد؟ → **router** المناسب في `app/routers/` + قالب في `app/templates/`.
- منطق أعمال (توليد، تحليل، تطبيع)؟ → وحدة خدمة في `app/` (وليس داخل router).
- جدول/عمود جديد؟ → `app/models.py` + ترحيل في `run_migrations()` + اختبار.
- إعداد جديد من البيئة؟ → `app/core/config.py` (وثّقه في `.env.example` و`README/DEPLOY`).
- API JSON جديد؟ → `app/routers/api.py`.

---

## 4. شجرة المستودع

```
dalili/
├── app/
│   ├── main.py            # مصنع التطبيق (create_app + lifespan + middleware) — يضمّ المسارات
│   ├── core/
│   │   ├── config.py      # المسارات، القوالب، الرموز الرئيسية master_codes()
│   │   └── security.py    # is_logged_in / is_owner / إعادات التوجيه الموحّدة
│   ├── routers/
│   │   ├── auth.py        # /login /logout /passcode/new /passcodes
│   │   ├── web.py         # / /dashboard /view/* /edit/* /delete/*
│   │   ├── generate.py    # /generate /generate/upload-file /generate/confirm|subject/*
│   │   ├── pwa.py         # /manifest.webmanifest /sw.js /offline
│   │   └── api.py         # /api/status /api/status/ai /api/specializations
│   ├── ai_api.py | ai_free.py | ai_generator.py   # خدمات الذكاء الاصطناعي
│   ├── models.py | database.py | slugs.py | file_parser.py | session_mw.py | seed.py
│   ├── templates/         # صفحات عربية RTL (+ offline.html)
│   └── static/            # CSS / JS / manifest.webmanifest / sw.js / icons
├── api/index.py           # مدخل Vercel Serverless (يستورد app)
├── desktop.py             # تشغيل كبرنامج حاسوب (نافذة أصلية pywebview)
├── scripts/               # build_desktop.py · make_icons.py · check_connections.py
├── tests/                 # pytest (قاعدة مؤقتة، بدون إنترنت)
├── docs/                  # ARCHITECTURE.md (هذا الملف) + ROADMAP.md
├── data/                  # (محلي) قاعدة SQLite — غير مُتتبَّعة في git
├── .github/workflows/     # بناء تلقائي: Windows/Linux/macOS + CI
├── pyproject.toml         # الحِزم + إعدادات ruff/pytest (متوافق مع uv)
├── Makefile               # أوامر مختصرة: install / run / test / lint / build-desktop
├── requirements*.txt      # للنشر (Vercel) و CI
├── run.py                 # تشغيل تطويري: python run.py
├── BUILD.md · DEPLOY.md · README.md
└── .python-version        # 3.12
```

> ملاحظة توافقية: `app/main.py` يُعيد تصدير `master_codes` ومنه `app`، لذا تعمل
> `api/index.py` و`desktop.py` و`scripts/check_connections.py` و`tests/` دون تغيير.

---

## 5. الحزمة التقنية «الأحدث والأسرع»

| الطبقة | الاختيار | لماذا هو الأحدث/الأسرع |
| --- | --- | --- |
| اللغة | **Python 3.12+** | أسرع من 3.11، مدعوم في CI وVercel |
| الخادم | **FastAPI 0.115+** على **Uvicorn** | ASGI غير متزامن، توثيق تلقائي، أسرع إطار بايثون شائع |
| التحقق | **Pydantic v2** | نواة Rust — أسرع بـ 5–50× من v1 |
| ORM | **SQLAlchemy 2.x** (+ psycopg3) | أسلوب 2.0، أداء أفضل مع Neon pooler |
| القوالب | **Jinja2** + JS خفيف بلا أُطر | صفحات فورية خفيفة، لا حاجة لبناء Node |
| الأدوات | **uv** (اختياري) · **ruff** · **pytest** | تثبيت فوري، فحص/تنسيق فائق السرعة |
| الخصوصية/المزامنة | **Neon PostgreSQL** (Serverless) | فرع فوري، Pooled connections، مجاني |
| الويب | **Vercel** | نشر بضغطة، حافة عالمية |
| الحاسوب | **pywebview 5** + **PyInstaller 6** | نافذة أصلية بحجم معقول، بايثون خالص |
| الهاتف | **PWA** (manifest + Service Worker) ← **Capacitor/TWA** لاحقاً | نفس الكود، بدون إعادة كتابة |

### بدائل مدروسة (ولماذا أُجّلت)

- **Tauri** لتطبيق الحاسوب: أنحف وأسرع بدءاً، لكنه يحتاج Rust وسلسلة بناء معقّدة — يُعاد النظر بعد استقرار الميزات.
- **Flet / Kivy / BeeWare** للهاتف: واجهة أصلية بلغة بايثون، لكنها تفرض **إعادة كتابة الواجهة** وتفقد ميزة PWA الفورية — لا داعي لها الآن.
- **HTMX/Alpine** في الواجهة: تحسين ممكن لاحقاً لتقليل JS يدوي، دون تغيير المعمارية.

---

## 6. كيف نضيف المشروع/نشتغل (دورة العمل)

```bash
# مرة واحدة
python -m venv .venv && source .venv/bin/activate   # (Windows: .venv\Scripts\activate)
pip install -r requirements.txt -r requirements-dev.txt

# يومياً
make run      # تشغيل على http://localhost:8000  (أو python run.py)
make test     # FREE_AI_ENABLED=0 pytest -q
make lint     # ruff check .
make build-desktop   # dist/dalili (أو .exe)

# أو باستعمال uv
uv sync && uv run dalili   # (بعد إضافة [project.scripts] إن رغبت)
```

**قواعد git المعتمدة:**

- فرع `main` مستقر دائماً، وكل ميزة في فرع قصير `feat/<اسم>` أو `fix/<اسم>` ثم PR.
- رسائل commit قصيرة بصيغة: `✨ ميزة:` / `🐛 إصلاح:` / `♻️ تنظيم:` / `📝 وثائق:`.
- CI (`.github/workflows/`) يشغّل الاختبارات والفحص وبناء سطح المكتب — لا يُدمج شيء أحمر.

---

## 7. خارطة الطريق

| المرحلة | الحالة | المحتوى |
| --- | --- | --- |
| **1. التنظيم** | ✅ اليوم | تقسيم `main.py` → `core/` + `routers/`، `pyproject.toml`، `Makefile`، ruff، pytest، وثائق المعمارية |
| **2. الصلابة** | ⏭️ التالية | اختبارات لكل router (generate/upload/auth/PWA)، CI للاختبارات + ruff، مخططات Pydantic للـ API، ترحيلات Alembic |
| **3. الهاتف** | ⏭️ | تغليف Capacitor/TWA + أيقونات splash + نشر Play Store |
| **4. المحتوى** | ⏭️ | بحث/تصفية في الأدلة والدروس، تصدير PDF مُحسّن، استيراد/تصدير حِزم تخصصات (JSON) |
| **5. التحسين** | ⏭️ | مزامنة دون اتصال (SQLite + مزامنة Neon)، i18n (عربي/فرنسي)، Tauri كبديل لتطبيق الحاسوب |

انظر `docs/ROADMAP.md` للتفاصيل والمهام القابلة للتنفيذ.
