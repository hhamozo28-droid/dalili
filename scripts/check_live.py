#!/usr/bin/env python3
"""
فحص رابط منشور (Vercel / أي استضافة) — تشخيص «الرابط المباشر لا يعمل»

الاستعمال:
    python scripts/check_live.py https://<project>.vercel.app [رمز-الدخول]
    MASTER_PASSCODE=... python scripts/check_live.py https://<project>.vercel.app

يختبر: الصفحة الرئيسية، /login، /manifest.webmanifest، /sw.js، /api/status،
/api/status/ai، ثم يحاول الدخول بالرمز الرئيسي (من الوسيط الثاني أو البيئة)
والوصول إلى /dashboard. ويطبع سبباً محتملاً لكل فشل.
"""
import os
import sys

import requests

OK, NO, WARN = "✅", "❌", "⚠️"


def check(base: str, passcode: str = "") -> int:
    base = base.rstrip("/")
    print(f"\n🔎 فحص الرابط: {base}\n" + "─" * 50)
    s = requests.Session()
    failures = 0

    def probe(path: str, allow=(200,), follow=True):
        nonlocal failures
        url = base + path
        try:
            r = s.get(url, timeout=25, allow_redirects=follow)
        except requests.RequestException as e:
            failures += 1
            print(f"{NO} GET {path} — تعذّر الاتصال: {type(e).__name__}")
            print("   ↳ السبب المحتمل: الرابط غير صحيح / المشروع غير منشور / حجب شبكة")
            return None
        if r.status_code not in allow:
            failures += 1
            print(f"{NO} GET {path} — HTTP {r.status_code}")
            hint = {
                401: "التنظير (Deployment Protection) مفعّل → Project Settings → Deployment Protection → Disabled",
                403: "محجوب من Vercel (Protection أو حصة) — راجع إعدادات المشروع",
                404: "المشروع غير موجود أو نقطة الدخول غير مكتشفة → تحقّق من app/main.py و Deployments",
                500: "خطأ في الدالة → افتح Deployments → Functions → Logs",
                502: "الدالة انهارت عند الإقلاع (استيراد/تبعيات) → راجع Logs",
                504: "تجاوز المهلة 60s (توليد AI بطيء) → اضبط GEMINI_API_KEY أو AI_PROVIDER=builtin",
            }.get(r.status_code, "")
            if hint:
                print(f"   ↳ {hint}")
            return r
        print(f"{OK} GET {path} — HTTP {r.status_code}")
        return r

    probe("/", allow=(200, 302))
    probe("/login")
    m = probe("/manifest.webmanifest")
    if m is not None and '"start_url"' not in m.text:
        failures += 1
        print(f"{NO} manifest لا يحتوي start_url")
    probe("/sw.js")

    st = probe("/api/status")
    if st is not None and st.status_code == 200:
        try:
            data = st.json()
            db = data.get("database", {})
            ai = data.get("ai", {})
            print(f"   ↳ قاعدة البيانات: {db.get('backend')} | AI: {ai.get('provider')} (السلسلة: {ai.get('chain')})")
            if ai.get("provider") == "builtin":
                print(f"{WARN} لا يوجد مزوّد AI خارجي — سيُستعمل المولد المدمج (اضبط GEMINI_API_KEY أو GITHUB_TOKEN)")
            if db.get("backend") == "sqlite":
                print(f"{WARN} SQLite على Serverless = بيانات مؤقتة (تُفقد عند إعادة التشغيل) — اضبط DATABASE_URL من Neon")
        except ValueError:
            failures += 1
            print(f"{NO} /api/status لا يُرجع JSON")

    ai_check = probe("/api/status/ai")
    if ai_check is not None and ai_check.status_code == 200:
        try:
            res = ai_check.json()
            print(f"   ↳ فحص AI: {'ناجح — ' + str(res.get('provider', 'free')) if res.get('ok') else 'فاشل — ' + str(res.get('error', ''))[:120]}")
        except ValueError:
            pass

    # دخول + لوحة (يتطلّب رمزاً رئيسياً — لا رمز مضمّن في الكود)
    if not passcode:
        print(f"{WARN} لم يُمرَّر رمز دخول (MASTER_PASSCODE) — تخطّي فحص الدخول و/dashboard")
    else:
        try:
            r = s.post(base + "/login", data={"code": passcode}, timeout=25, allow_redirects=False)
            if r.status_code == 302 and r.headers.get("location") == "/dashboard":
                print(f"{OK} POST /login — الدخول بالرمز الرئيسي ناجح")
                d = s.get(base + "/dashboard", timeout=25, allow_redirects=False)
                if d.status_code == 200:
                    print(f"{OK} GET /dashboard — لوحة الأساتذة تظهر")
                else:
                    failures += 1
                    print(f"{NO} GET /dashboard — HTTP {d.status_code} (الجلسة/الكوكي لا تعمل → تحقّق من SECRET_KEY)")
            else:
                failures += 1
                print(f"{NO} POST /login — HTTP {r.status_code} (رمز غير مقبول؟ تحقّق من MASTER_PASSCODE في بيئة الخادم)")
        except requests.RequestException as e:
            failures += 1
            print(f"{NO} POST /login — {type(e).__name__}")

    print("─" * 50)
    print(f"{OK} الرابط يعمل" if failures == 0 else f"{NO} عدد المشاكل: {failures}")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("الاستعمال: python scripts/check_live.py https://<project>.vercel.app [رمز-الدخول]")
        sys.exit(2)
    code = sys.argv[2] if len(sys.argv) > 2 else os.environ.get("MASTER_PASSCODE", "")
    sys.exit(check(sys.argv[1], code))
