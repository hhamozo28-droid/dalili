"""
إعدادات التطبيق المركزية (config)

كل الثوابت والمسارات التي تحتاجها بقية الوحدات تُعرَّف هنا مرّة واحدة:
  - مسارات المشروع (app/ templates/ static/)
  - قوالب Jinja2 المشتركة
  - الرموز الرئيسية للدخول — تُقرأ من متغيّرات البيئة فقط (لا رموز مضمّنة في الكود)
  - مفتاح الجلسات من البيئة (أو مفتاح عشوائي مؤقّت للعملية الحالية)
"""
import os
import secrets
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

# ===== حدود الرفع =====
UPLOAD_MAX_BYTES = 10 * 1024 * 1024  # 10 ميغابايت


def _split_env(name: str) -> set:
    """قراءة قائمة مفصولة بفاصلة من متغيّر بيئة"""
    raw = os.environ.get(name, "") or ""
    return {c.strip() for c in raw.split(",") if c.strip()}


def master_codes() -> set:
    """
    الرموز الرئيسية الدائمة (لا تُستهلك): تُقرأ من MASTER_PASSCODE و INITIAL_PASSCODE.

    لا يوجد أي رمز مضمّن في الكود — على Vercel/الإنتاج اضبط MASTER_PASSCODE في
    متغيّرات البيئة. إن لم يُضبط أي رمز، يعمل التطبيق بالرموز العادية فقط
    (التي ينشئها seed) ولا يمكن إنشاء رموز جديدة من الواجهة.
    """
    return _split_env("MASTER_PASSCODE") | _split_env("INITIAL_PASSCODE")


def owner_codes() -> set:
    """الرموز التي يسمح لها بإنشاء رموز دخول جديدة: OWNER_PASSCODE أو كل الرموز الرئيسية"""
    owners = _split_env("OWNER_PASSCODE")
    return owners or master_codes()


_ephemeral_secret: str | None = None


def secret_key() -> str:
    """
    مفتاح توقيع الجلسات من SECRET_KEY.
    إن لم يُضبط نولّد مفتاحاً عشوائياً لهذه العملية (آمن، لكن الجلسات تنتهي مع
    إعادة التشغيل) — لا نستعمل أبداً قيمة افتراضية معروفة.
    """
    global _ephemeral_secret
    value = (os.environ.get("SECRET_KEY") or "").strip()
    if value:
        return value
    if _ephemeral_secret is None:
        _ephemeral_secret = secrets.token_urlsafe(32)
        print("⚠️ SECRET_KEY غير مضبوط — تم توليد مفتاح مؤقّت لهذه العملية (الجلسات لن تدوم بعد إعادة التشغيل)")
    return _ephemeral_secret
