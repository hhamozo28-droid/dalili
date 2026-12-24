# 📦 تغليف التطبيق — حاسوب + هاتف (أحدث الأدوات)

المشروع **مصدر واحد**: تطبيق FastAPI + واجهة RTL. كل الأغلفة تستهلك نفس الكود/الرابط.

| الغلاف | الأدوات (الأحدث) | الناتج |
| --- | --- | --- |
| 🌐 ويب | Vercel + Neon (Serverless) | https://dalili-hamozo28.vercel.app |
| 📱 PWA | manifest + Service Worker + أيقونات | تثبيت من المتصفح مباشرةً |
| 🤖 Android / iOS | **Capacitor 7** (يغلّف PWA المنشور) | APK/AAB + IPA |
| 💻 حاسوب | **pywebview 5** + **PyInstaller 6** (ملف تنفيذي واحد) | `dist/dalili` / `dalili.exe` |

---

## 1) 💻 تطبيق الحاسوب (pywebview + PyInstaller)

```bash
pip install -r requirements.txt -r requirements-desktop.txt

python desktop.py                # نافذة أصلية
python desktop.py --browser      # فتح في المتصفح الافتراضي
python desktop.py --check        # اختبار سريع (تشغيل الخادم ثم الخروج)

python scripts/build_desktop.py  # ملف تنفيذي واحد: dist/dalili (أو dist/dalili.exe)
```

- **الأسرار محلياً:** عند أول تشغيل يولّد `desktop.py` مفتاح جلسات ورمز دخول رئيسياً
  ويحفظهما بأذونات `0600` في مجلد بيانات المستخدم:
  - Windows: `%APPDATA%/dalili` · Linux: `~/.local/share/dalili` · macOS: `~/Library/Application Support/dalili`
  - الملفّان: `secret.key` و`master_passcode.txt` (يُطبع الرمز في الطرفية عند التشغيل).
  - يمكن تجاوزهما بضبط `SECRET_KEY` و`MASTER_PASSCODE` في البيئة.
- **البناء التلقائي:** `.github/workflows/build-desktop.yml` يبني Windows/Linux/macOS
  ويرفع الملفات التنفيذية كـ Artifacts في كل دفع إلى `main`.

## 2) 📱 تطبيق الهاتف (Capacitor 7)

المجلد `mobile/` جاهز (إعداد + أيقونات + تعليمات):

```bash
cd mobile
npm install
npx cap add android     # إنشاء مشروع Android (مرّة واحدة)
npx cap add ios         # على macOS فقط
npx cap sync
npx cap open android    # Android Studio → Build APK / AAB
```

- العنوان مضبوط مسبقاً في `mobile/capacitor.config.json`:
  `server.url = https://dalili-hamozo28.vercel.app` و`allowNavigation = [dalili-hamozo28.vercel.app, dalili-dusky.vercel.app]`.
- **تجربة سريعة بدون Android Studio:** افتح الرابط في متصفح الهاتف → «تثبيت التطبيق» (PWA).
- **بناء APK محلياً:** `cd mobile && npm install && npx cap add android && npx cap sync android && npm run build:apk`
  ثم `adb install -r android/app/build/outputs/apk/debug/app-debug.apk`.
- **بديل أسرع لـ Google Play فقط:** TWA عبر **Bubblewrap**:
  ```bash
  npx @bubblewrap/cli init --manifest https://dalili-hamozo28.vercel.app/manifest.webmanifest
  npx @bubblewrap/cli build
  ```
- **PWA مباشرةً (بدون متاجر):** من المتصفح: زر «📲 تثبيت التطبيق» أو «إضافة إلى الشاشة الرئيسية».

## 3) ⚡ الأداء بعد النشر

| التحسين | المكان | الأثر |
| --- | --- | --- |
| ضغط gzip للردود (> 500 بايت) | `GZipMiddleware` في `app/main.py` | HTML/JSON أصغر بنسبة ~70% |
| تخزين مؤقّت للأصول الثابتة (7 أيام، immutable) | `_prepare_request` في `app/main.py` | تحميل فوري للـ CSS/JS/الأيقونات |
| فهارس قاعدة البيانات | `INDEXES` + `ensure_indexes()` في `app/database.py` | استعلامات اللوحة/العرض أسرع |
| `joinedload` / `selectinload` | `app/routers/web.py` و`api.py` | إزالة استعلامات N+1 |
| تخزين مؤقّت لقائمة التخصصات (TTL 20ث) | `app/routers/api.py` (`?fresh=1` للتجاوز) | أقل استعلامات على Neon |
| حارس جودة المخرجات + مهل زمنية | `app/ai_generator.py` / `ai_api.py` | لا محتوى مقطوع ولا تعليق للطلب |
| Service Worker v2 | `app/static/sw.js` | تحديث الأصول المخزّنة عند الإصدار الجديد |
