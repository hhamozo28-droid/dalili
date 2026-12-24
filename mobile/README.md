# 📱 تغليف الهاتف (Capacitor) — dalili

هذا المجلد يغلّف **نفس تطبيق الويب المنشور** (`https://dalili-hamozo28.vercel.app`)
كتطبيق هاتف أصلي لنظامي Android و iOS باستعمال **Capacitor 7**، دون إعادة كتابة أي واجهة.

> لماذا Capacitor؟ لأن التطبيق PWA أصلاً (نفس الكود)، وCapacitor يضيف:
> أيقونة/شاشة بداية أصلية، إشعارات، مشاركة، تخزين آمن… مع تحديث فوري للمحتوى من الويب.

## المتطلبات
- Node.js 20+
- Android Studio (لـ Android) / Xcode على macOS (لـ iOS)

## الخطوات (مرّة واحدة)
```bash
cd mobile
npm install
npx cap add android      # ينشئ مشروع Android
npx cap add ios          # (على macOS فقط)
npx cap sync             # ينسخ الإعدادات والأصول
npx cap open android     # يفتح Android Studio للبناء/التشغيل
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
- الرابط الافتراضي مضبوط في `capacitor.config.json` → `server.url`. غيّره إلى نطاقك إن استعملت نطاقاً خاصاً.
- لا تضع أي أسرار في هذا المجلد؛ التطبيق يقرأ كل شيء من الخادم.
