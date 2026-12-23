"""
مدخل Vercel Serverless — يغلّف تطبيق FastAPI
الرابط: https://<project>.vercel.app/...  ->  /api/index
"""
import os
import sys

# إضافة جذر المشروع إلى مسار الاستيراد حتى نتمكن من استيراد حزمة app
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from app.main import app  # noqa: E402,F401  (Vercel يبحث عن المتغير app)
