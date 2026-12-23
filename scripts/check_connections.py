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
        from app.database import db_backend, engine, run_migrations
        from app.models import init_db
        from sqlalchemy import text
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


def check_gemini():
    print("\n— 2) Google Gemini —")
    try:
        from app.ai_api import api_key, ai_status, check_connection
        st = ai_status()
        if not api_key():
            print(f"{NO} GEMINI_API_KEY غير مضبوط — التطبيق سيستعمل المولد المدمج (بدون AI)")
            return False
        print(f"   المفتاح: {st['key_preview']} | النموذج: {st['model']}")
        res = check_connection()
        if res.get("ok"):
            print(f"{OK} Gemini متصل — الرد: {res.get('reply', '')!r}")
            return True
        print(f"{NO} فشل: {res.get('error')}")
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
    results = [check_db(), check_gemini(), check_config()]
    print("\n" + "=" * 60)
    print("النتيجة:", f"{sum(results)}/{len(results)} اتصالات جاهزة")
    sys.exit(0 if all(results) else 1)
