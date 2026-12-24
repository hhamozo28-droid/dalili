# 🗺️ خارطة الطريق (ROADMAP)

مهام مرتّبة حسب الأولوية، كل واحدة قابلة للتنفيذ مباشرة في هذا المستودع.

## ✅ المرحلة 1 — تنظيم المستودع (منجزة)

- [x] تقسيم `app/main.py` إلى `app/core/` (الإعدادات والأمان) + `app/routers/` (auth / web / generate / pwa / api)
- [x] `pyproject.toml` (الحِزم + extras: dev / desktop + إعدادات ruff وpytest)
- [x] `Makefile` (install / run / test / lint / fmt / build-desktop / clean)
- [x] `.python-version` = 3.12
- [x] فحص `ruff` نظيف على كامل المستودع
- [x] `docs/ARCHITECTURE.md` + `docs/ROADMAP.md`
- [x] CI: `.github/workflows/ci.yml` (ruff + pytest)
- [x] تصحيح `requirements-dev.txt` (httpx + ruff)

## ✅ المرحلة 1.5 — تحسين ما بعد النشر (منجزة)

- [x] إزالة كل الأسرار من الكود: `MASTER_PASSCODE` / `OWNER_PASSCODE` / `SECRET_KEY` من البيئة فقط (+ حارس اختبار يمنع الانحدار)
- [x] نسخة الحاسوب تولّد أسرارها المحلية في مجلد بيانات المستخدم (0600)
- [x] ضغط gzip + ترويسات تخزين الأصول + فهارس قاعدة البيانات + `joinedload/selectinload` + تخزين مؤقّت للتخصصات
- [x] تحسين واجهة الأستاذ على الهاتف (أهداف لمس 44px، حقول 16px بلا تكبير، ترويسة لاصقة، تمرير أفقي، safe-area)
- [x] تغليف الهاتف: `mobile/` (Capacitor 7) + توثيق TWA/Bubblewrap — `docs/PACKAGING.md`
- [x] CI: مصفوفة Python 3.11/3.12/3.13 + lint + smoke + فحص مدخل الحاسوب

## 🔜 المرحلة 2 — الصلابة والجودة

- [ ] اختبارات إضافية: `generate/upload-file` (PDF/DOCX/TXT + fallback regex)، `/generate/confirm/*`، `/generate/subject/*`
- [x] CI للأتمتة: `.github/workflows/ci.yml` يشغّل `ruff check .` و`FREE_AI_ENABLED=0 pytest -q` على Python 3.12
- [ ] مخططات Pydantic للـ API (`app/schemas.py`): `SpecializationOut`، `SubjectOut`، `StatusOut`
- [ ] استبدال `run_migrations()` اليدوي بـ **Alembic** (مع الإبقاء على التوافق مع SQLite المحلي)
- [ ] تقسيم `app/ai_generator.py` (المولد المدمج) إلى وحدة مستقلة `app/builtin_generator.py`

## 📱 المرحلة 3 — تطبيق الهاتف للمتاجر

- [ ] التحقّق من PWA: `lighthouse` ≥ 90 (Performance / PWA)
- [ ] أيقونات + splash screens عبر `scripts/make_icons.py`
- [ ] تغليف **Capacitor** (أو TWA من Bubblewrap) يغلّف الموقع المنشور على Vercel
- [ ] قائمة تحقّق النشر: سياسة الخصوصية، لقطات شاشة، وصف عربي/فرنسي

## 📚 المرحلة 4 — المحتوى والتجربة

- [ ] بحث وتصفية في لوحة الأساتذة (تخصص / مادة / نوع / مصدر التوليد)
- [ ] تصدير PDF محسّن (ترويسة، فهرس، أرقام صفحات)
- [ ] استيراد/تصدير حِزم تخصصات (`.json`) لتبادلها بين الأساتذة
- [ ] صفحة «حول» + إحصاءات لكل تخصص (أدلة/دروس)

## ⚙️ المرحلة 5 — الأداء والتحسين

- [ ] المزامنة دون اتصال: قاعدة محلية + مزامنة مع Neon عند عودة الشبكة
- [ ] i18n: عربي (RTL) + فرنسي (LTR) لكل القوالب
- [ ] دراسة **Tauri** كبديل لتطبيق الحاسوب (حجم أقل، بدء أسرع)
- [ ] فهارس قاعدة بيانات على `subjects.specialization_id` و`guides.subject_id`

---

### كيف تُساهم؟

1. اختر مهمة من القائمة وافتح فرعاً: `git checkout -b feat/<اسم>`.
2. اتبع قاعدة الطبقات في `docs/ARCHITECTURE.md` (router رفيع + خدمة + اختبار).
3. شغّل `make lint && make test` قبل الدفع.
4. افتح Pull Request إلى `main`.
