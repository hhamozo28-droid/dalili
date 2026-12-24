"""
إعدادات التطبيق المركزية (config)

كل الثوابت والمسارات التي تحتاجها بقية الوحدات تُعرَّف هنا مرّة واحدة:
  - مسارات المشروع (app/ templates/ static/)
  - قوالب Jinja2 المشتركة
  - الرموز الرئيسية للدخول (hamozo28 + MASTER_PASSCODE / INITIAL_PASSCODE)
"""
import os
from pathlib import Path

from fastapi.templating import Jinja2Templates

# ===== المسارات =====
APP_DIR = Path(__file__).resolve().parent.parent          # app/
PROJECT_ROOT = APP_DIR.parent                             # جذر المستودع
TEMPLATES_DIR = APP_DIR / "templates"
STATIC_DIR = APP_DIR / "static"

# ===== الهوية =====
APP_NAME = "dalili"
APP_TITLE = "dalili — التكوين المهني"

# قوالب HTML المشتركة بين كل المسارات (routers)
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

# ===== الرموز الرئيسية =====
# الرمز الرئيسي الدائم — يعمل دائماً ولا يُستهلك
DEFAULT_MASTER_PASSCODE = "hamozo28"
# صاحب هذا الرمز وحده يمكنه توليد رموز دخول إضافية للأساتذة
OWNER_CODE = "hamozo28"

# ===== حدود الرفع =====
UPLOAD_MAX_BYTES = 10 * 1024 * 1024  # 10 ميغابايت


def master_codes() -> set:
    """الرموز الرئيسية المقبولة: hamozo28 دائماً + ما هو مضبوط في البيئة"""
    codes = {DEFAULT_MASTER_PASSCODE}
    raw = ",".join([
        os.environ.get("MASTER_PASSCODE", ""),
        os.environ.get("INITIAL_PASSCODE", ""),
    ])
    for c in raw.split(","):
        c = c.strip()
        if c:
            codes.add(c)
    return codes
