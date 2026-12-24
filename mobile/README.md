# 📱 تغليف الهاتف (Capacitor) — dalili

هذا المجلد يغلّف **نفس تطبيق الويب المنشور** (`https://dalili-hamozo28.vercel.app`)
كتطبيق هاتف أصلي لنظامي Android و iOS باستعمال **Capacitor 7**، دون إعادة كتابة أي واجهة.

> لماذا Capacitor؟ لأن التطبيق PWA أصلاً (نفس الكود)، وCapacitor يضيف:
> أيقونة/شاشة بداية أصلية، إشعارات، مشاركة، تخزين آمن… مع تحديث فوري للمحتوى من الويب.

## الإعداد الحالي (`capacitor.config.json`)
| المفتاح | القيمة | المعنى |
| --- | --- | --- |
| `appId` | `dz.dalili.app` | معرّف الحزمة (Android/iOS) |
| `appName` | `dalili` | الاسم تحت الأيقونة |
| `webDir` | `www` | صفحة الاحتياط المحلية (تظهر إن انقطع الإنترنت) |
| `server.url` | `https://dalili-hamozo28.vercel.app` | التطبيق يُحمَّل مباشرة من Vercel |
| `server.allowNavigation` | نطاقات `*.vercel.app` الخاصة بالمشروع | يسمح بالتنقّل داخل التطبيق دون فتح المتصفح |

غيّر `server.url` إن ربطت نطاقاً خاصاً.

## 1) أسرع تجربة على الهاتف — بدون بناء (PWA)
1. افتح `https://dalili-hamozo28.vercel.app` في متصفح الهاتف.
2. **Android/Chrome:** القائمة ⋮ ← «تثبيت التطبيق» (أو زر «📲 تثبيت التطبيق» داخل التطبيق).
3. **iPhone/Safari:** زر المشاركة ← «إضافة إلى الشاشة الرئيسية».
4. ادخل بالرمز `hamozo28` → ستُفتح لوحة الأساتذة بملء الشاشة مثل أي تطبيق.

## 2) تجربة غلاف Capacitor (APK حقيقي)

**المطلوب:** Node.js 20+، Java 17، Android Studio (أو Android SDK + `adb`).
هذه الخطوات تُنفَّذ على جهازك (البناء الأصلي يحتاج Android SDK غير متوفّر في بيئات CI العادية):

```bash
cd mobile
npm install                 # مثبّت مسبقاً في المستودع إن استعملت npm ci
npx cap add android         # مرّة واحدة — ينشئ مشروع Android
npx cap sync android        # ينسخ الإعدادات والأصول
npx cap run android         # يبني ويثبّت على هاتف/محاكي موصول بـ adb
# أو: npx cap open android  ← يفتح Android Studio (Build → Build APK)
```

اختصارات جاهزة في `package.json`:
```bash
npm run sync:android     # مزامنة الإعدادات
npm run build:apk        # يبني APK تصحيح: android/app/build/outputs/apk/debug/app-debug.apk
npm run build:aab        # حزمة نشر Google Play (تحتاج keystore)
```

تثبيت APK يدوياً على الهاتف:
```bash
adb install -r android/app/build/outputs/apk/debug/app-debug.apk
```
أو انسخ ملف `.apk` إلى الهاتف وافتحه (مع السماح بـ «تثبيت من مصادر غير معروفة»).

**iOS (macOS فقط):**
```bash
npx cap add ios
npx cap sync ios
npx cap open ios            # Xcode → اختر هاتفك → Run
```

## بعد أي تغيير في الإعداد
```bash
npx cap sync
```
أو من جذر المستودع: `make mobile-sync`.

## بديل بدون كود أصلي (TWA)
لنشر نسخة Android فقط وبأسرع وقت يمكن استعمال **Bubblewrap** (TWA) لتغليف نفس الرابط
في حزمة AAB قابلة للرفع على Google Play — انظر `docs/PACKAGING.md`.

## ملاحظات
- لا تضع أي أسرار في هذا المجلد؛ التطبيق يقرأ كل شيء من الخادم.
- `android/` و`ios/` و`node_modules/` مستثناة من Git (تُولَّد محلياً).
- إن ظهرت صفحة «جارٍ فتح التطبيق…» فمعناها أن اتصال الإنترنت انقطع؛ التطبيق يحتاج الشبكة
  لجلب الصفحات (أما PWA المثبّتة فتعمل بدون إنترنت للصفحات التي زرتها سابقاً).
