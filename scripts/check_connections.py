#!/usr/bin/env python3
"""
فحص الاتصالات الثلاثة لتطبيق dalili:
  1) قاعدة البيانات (SQLite محلياً أو Neon/Postgres عبر DATABASE_URL)
  2) Google Gemini (GEMINI_API_KEY)
  3) إعدادات النشر (SECRET_KEY / MASTER_PASSCODE)

الاستعمال:
    python scripts/check_connections.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from dotenv import load_dotenv  # noqa: E402

load_dotenv(os.path.join(ROOT, ".env"))

OK = "✅"
NO = "❌"


def check_db():
    print("\n— 1) قاعدة البيانات —")
    try:
        from sqlalchemy import text

        from app.database import db_backend, engine, run_migrations
        from app.models import init_db
        init_db()
        run_migrations()
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        host = engine.url.host or "ملف محلي"
        print(f"{OK} متصلة ({db_backend()}) — {host}")
        print(f"   الرابط: {engine.url.render_as_string(hide_password=True)}")
        return True
    except Exception as e:
        print(f"{NO} فشل الاتصال: {type(e).__name__}: {str(e)[:300]}")
        print("   تحقق من DATABASE_URL (Neon) أو صلاحية مجلد data/ لـ SQLite")
        return False


def check_ai():
    print("\n— 2) الذكاء الاصطناعي (Gemini أو أداة مجانية بدون مفتاح) —")
    try:
        from app import ai_free
        from app.ai_api import ai_status, api_key, check_connection
        st = ai_status()
        print(f"   المزوّد النشط: {st['provider']} | السلسلة: {' → '.join(st['chain'])}")
        if api_key():
            print(f"   Gemini: المفتاح {st['gemini']['key_preview']} | {st['gemini']['model']}")
        else:
            print("   Gemini: لا مفتاح (اختياري)")
        for pr in ai_free.providers():
            print(f"   أداة مجانية: {pr['name']} — {pr['url']} ({pr['models'][0]})")
        res = check_connection()
        if res.get("ok"):
            print(f"{OK} AI متصل عبر «{res.get('provider')}» — الرد: {res.get('reply', '')!r}")
            return True
        print(f"{NO} لا يوجد مزوّد AI يعمل الآن: {str(res.get('error'))[:200]}")
        print("   → التطبيق سيستعمل المولد المدمج تلقائياً (كل شيء يعمل بدون AI)")
        return False
    except Exception as e:
        print(f"{NO} استثناء: {type(e).__name__}: {str(e)[:300]}")
        return False


def check_config():
    print("\n— 3) إعدادات التطبيق —")
    from app.main import master_codes
    codes = sorted(master_codes())
    print(f"{OK} الرموز الرئيسية الدائمة: {', '.join(codes)}")
    secret = os.environ.get("SECRET_KEY", "")
    if not secret or secret.startswith("dalili-"):
        print(f"{NO} SECRET_KEY غير مضبوط (يُستعمل الافتراضي — غيّره على Vercel)")
        return False
    print(f"{OK} SECRET_KEY مضبوط ({len(secret)} حرفاً)")
    return True


if __name__ == "__main__":
    print("=" * 60)
    print("فحص اتصالات dalili")
    print("=" * 60)
    results = [check_db(), check_ai(), check_config()]
    print("\n" + "=" * 60)
    print("النتيجة:", f"{sum(results)}/{len(results)} اتصالات جاهزة")
    sys.exit(0 if all(results) else 1)
