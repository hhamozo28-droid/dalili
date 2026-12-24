# دليل البناء — dalili كبرنامج حاسوب وهاتف

> التطبيق مكتوب بـ **Python (FastAPI)**، ويُبنى من الكود نفسه إلى:
> 1. **تطبيق ويب** (يعمل على أي متصفح — محلياً أو على Vercel)
> 2. **تطبيق هاتف** (PWA قابل للتثبيت على Android و iPhone بدون متجر)
> 3. **برنامج حاسوب** (ملف تنفيذي واحد `.exe` / Linux / macOS بنافذة أصلية)

---

## 1) التشغيل المحلي (الأساس)

```bash
python -m venv .venv
# Windows:  .venv\Scripts\activate
source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env        # اختياري: ضع GEMINI_API_KEY أو اتركه فارغاً (مزودات مجانية + مولد مدمج)
python run.py               # http://localhost:8000
```

الدخول: الرمز الرئيسي الدائم `hamozo28` (صاحب التطبيق)، وهو الوحيد الذي يُنشئ رموز دخول للأساتذة
(كل رمز يُستخدم **مرة واحدة فقط**).

---

## 2) تطبيق الهاتف (PWA — الأسرع، بدون متجر)

التطبيق مهيّأ بالكامل كـ PWA:
`app/static/manifest.webmanifest` + `app/static/sw.js` + الأيقونات في `app/static/icons/`.

**التثبيت على الهاتف:**
1. افتح رابط التطبيق في المتصفح (Chrome على Android / Safari على iPhone) — بعد نشره على Vercel أو أي HTTPS.
2. **Android/Chrome:** قائمة ⋮ ← «تثبيت التطبيق» أو زر **📲 تثبيت التطبيق** داخل التطبيق.
3. **iPhone/Safari:** زر المشاركة ← «إضافة إلى الشاشة الرئيسية».
4. يصبح التطبيق بأيقونته الخاصة، بملء الشاشة (بدون شريط المتصفح)، ويعمل بدون إنترنت للصفحات التي زرتها سابقاً.
5. على **الحاسوب (Chrome/Edge):** أيقونة التثبيت في شريط العنوان ← يعمل كتطبيق مستقل بنافذة خاصة.

> ملاحظة: التثبيت يشترط **HTTPS** (أو localhost). على Vercel مجاني وتلقائي.

### 📲 تجربة التطبيق على الهاتف (خطوتان)

**أ) كـ PWA (فوري، بدون أي أدوات):**
1. افتح `https://dalili-hamozo28.vercel.app` في متصفح الهاتف.
2. **Android/Chrome:** ⋮ ← «تثبيت التطبيق» · **iPhone/Safari:** مشاركة ← «إضافة إلى الشاشة الرئيسية».
3. ادخل بالرمز `hamozo28` — يعمل بملء الشاشة وبدون شريط المتصفح.

**ب) كغلاف Capacitor (APK حقيقي):** الإعداد جاهز في `mobile/capacitor.config.json`
(`server.url = https://dalili-hamozo28.vercel.app`) — على جهاز فيه Node 20+ وAndroid Studio/Java 17:
```bash
cd mobile
npm install
npx cap add android     # مرّة واحدة
npx cap sync android    # ينسخ الإعدادات
npm run build:apk       # ← android/app/build/outputs/apk/debug/app-debug.apk
adb install -r android/app/build/outputs/apk/debug/app-debug.apk
```
تفاصيل iOS والخطوات الكاملة: [mobile/README.md](mobile/README.md).

### متجر Google Play (اختياري لاحقاً)
بعد النشر على HTTPS، يمكن تغليف نفس الرابط كـ TWA (Trusted Web Activity) بأداة
[Bubblewrap](https://github.com/GoogleChromeLabs/bubblewrap) بدون تغيير أي كود:

```bash
npm i -g @bubblewrap/cli
bubblewrap init --manifest https://<مشروعك>.vercel.app/manifest.webmanifest
bubblewrap build
```

---

## 3) برنامج الحاسوب (نافذة أصلية + ملف تنفيذي واحد)

التشغيل كنافذة مكتبية (بدون متصفح):

```bash
pip install -r requirements.txt -r requirements-desktop.txt   # pywebview + pyinstaller
python desktop.py              # نافذة أصلية (WebView النظام)
python desktop.py --browser    # أو: في المتصفح الافتراضي
python desktop.py --check      # اختبار سريع: يشغّل الخادم ثم يخرج
```

التجميع إلى ملف تنفيذي واحد:

```bash
python scripts/build_desktop.py            # ← dist/dalili.exe (Windows) أو dist/dalili (Linux/macOS)
python scripts/build_desktop.py --console  # نسخة تُظهر الطرفية (للتشخيص)
```

- **PyInstaller يبني لكل نظام على نظامه:** لتوليد `.exe` شغّل الأمر على Windows.
- **بدون أي أدوات محلية:** ملف `.github/workflows/build-desktop.yml` يبني تلقائياً
  نسخ **Windows + Linux + macOS** عند كل دفع إلى `main`، وتُنزَّل من صفحة
  **Actions → build-desktop → Artifacts** في GitHub.
- قاعدة البيانات في نسخة الحاسوب تُخزَّن في مجلد بيانات المستخدم:
  - Windows: `%APPDATA%\dalili\dalili.db`
  - Linux: `~/.local/share/dalili/dalili.db`
  - macOS: `~/Library/Application Support/dalili/dalili.db`
  - يمكن تغييرها بـ `DALILI_DATA_DIR`.
- على Linux تحتاج مكتبة WebView للنظام: `sudo apt install python3-gi gir1.2-webkit2-4.1`
  (أو `qt6-webengine`). Windows وmacOS لا يحتاجان شيئاً (WebView2 / WKWebView مدمجان).

---

## 4) النشر على الويب (Vercel + Neon)

انظر [DEPLOY.md](DEPLOY.md) — نفس الكود يُنشر كـ Serverless:

| المتغيّر | الغرض |
| --- | --- |
| `DATABASE_URL` | Neon / PostgreSQL (مفضّل: رابط `-pooler`) |
| `GEMINI_API_KEY` | ذكاء اصطناعي Gemini (مجاني، اختياري) |
| `GITHUB_TOKEN` | GitHub Models مجاني بدون مفتاح AI (اختياري) |
| `SECRET_KEY` | مفتاح جلسات طويل عشوائي |
| `MASTER_PASSCODE` | رموز رئيسية إضافية (اختياري) |

بدون أي مفتاح: يعمل التطبيق بسلسلة مزوّدات مجانية ثم **المولد المدمج**.

---

## 5) الاختبارات

```bash
pip install -r requirements-dev.txt
FREE_AI_ENABLED=0 pytest -q      # 12 اختباراً: الدخول، الرموز لمرة واحدة، التوليد، التعديل، الحذف، PWA
```

---

## 6) تحديث الأيقونات

```bash
python scripts/make_icons.py     # يولّد كل الأيقونات في app/static/icons و favicon
```

---

## 7) ملخص المسارات

| الأمر | النتيجة |
| --- | --- |
| `python run.py` | تطبيق ويب محلي |
| `python desktop.py` | برنامج حاسوب (نافذة أصلية) |
| `python scripts/build_desktop.py` | ملف تنفيذي واحد للحاسوب |
| PWA (manifest + sw) | تطبيق هاتف/حاسوب قابل للتثبيت من المتصفح |
| `python scripts/check_connections.py` | فحص القاعدة + الذكاء الاصطناعي + الإعدادات |
