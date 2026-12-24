"""
تطبيق dalili — تطبيق تعليمي للأساتذة (التكوين المهني)

نقطة الدخول: تُنشئ تطبيق FastAPI، تربط الوسائط (middleware)، تهيّئ قاعدة
البيانات، ثم تُضمّ المسارات المقسمة في app/routers/:
  - auth.py      : الدخول والرموز
  - web.py       : الصفحات (اللوحة، العرض، التعديل، الحذف)
  - generate.py  : التوليد بالذكاء الاصطناعي (نص مباشر أو من ملف برنامج)
  - pwa.py       : تطبيق الويب التقدّمي (manifest / sw / offline)
  - api.py       : مسارات JSON (الحالة، التخصصات)
"""
import secrets
from contextlib import asynccontextmanager

from dotenv import load_dotenv

load_dotenv()

import os  # noqa: E402

from fastapi import FastAPI, Request  # noqa: E402
from fastapi.middleware.gzip import GZipMiddleware  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

from .core.config import APP_TITLE, STATIC_DIR, master_codes, secret_key  # noqa: E402,F401 (master_codes يُعاد تصديره)
from .database import SessionLocal, run_migrations  # noqa: E402
from .models import Passcode, init_db  # noqa: E402
from .routers import api as api_router  # noqa: E402
from .routers import auth as auth_router  # noqa: E402
from .routers import generate as generate_router  # noqa: E402
from .routers import pwa as pwa_router  # noqa: E402
from .routers import web as web_router  # noqa: E402
from .session_mw import AdaptiveSessionMiddleware  # noqa: E402

_db_ready = False


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """تهيئة قاعدة البيانات والرموز عند بدء التشغيل (بديل on_event القديم)"""
    _ensure_db_ready()
    yield


def create_app() -> FastAPI:
    """مصنع التطبيق (app factory) — يسهّل الاختبار والتشغيل المتعدّد"""
    application = FastAPI(title=APP_TITLE, lifespan=lifespan)

    # كوكي الجلسة يتكيّف تلقائياً: SameSite=None+Secure على HTTPS (Vercel / معاينة e2b داخل iframe)
    application.add_middleware(AdaptiveSessionMiddleware, secret_key=secret_key())

    # ضغط الردود (gzip) — يقلّل حجم HTML/JSON بنسبة كبيرة ويسرّع الواجهة على الهاتف
    application.add_middleware(GZipMiddleware, minimum_size=500, compresslevel=6)
    application.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    application.include_router(auth_router.router)
    application.include_router(web_router.router)
    application.include_router(generate_router.router)
    application.include_router(pwa_router.router)
    application.include_router(api_router.router)

    STATIC_CACHE = os.environ.get("STATIC_CACHE_CONTROL", "public, max-age=604800, immutable")

    @application.middleware("http")
    async def _prepare_request(request: Request, call_next):
        """تهيئة قاعدة البيانات عند أول طلب + ترويسات تخزين مؤقّت للأصول الثابتة"""
        _ensure_db_ready()
        response = await call_next(request)
        if request.url.path.startswith("/static/"):
            response.headers.setdefault("Cache-Control", STATIC_CACHE)
        # ترويسات أمان أساسية (لا تمنع العرض داخل iframe في بيئات المعاينة)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        return response

    return application


def _ensure_db_ready():
    """تهيئة قاعدة البيانات عند أول طلب (مهم على Vercel Serverless)"""
    global _db_ready
    if _db_ready:
        return
    try:
        init_db()
        run_migrations()
        _seed_passcodes()
        _db_ready = True
    except Exception as e:
        print(f"⚠️ Database warning: {e}")


def _seed_passcodes():
    """إنشاء/تثبيت الرموز الرئيسية الدائمة عند التشغيل"""
    db = SessionLocal()
    try:
        for code in sorted(master_codes()):
            row = db.query(Passcode).filter(Passcode.code == code).first()
            if not row:
                db.add(Passcode(code=code, is_master=True, used=False))
                db.commit()
                print(f"👑 رمز الدخول الرئيسي (دائم): {code}")
            elif not row.is_master or row.used:
                # رمز رئيسي يجب أن يبقى صالحاً دائماً
                row.is_master = True
                row.used = False
                row.used_at = None
                db.commit()
        # رموز أوّلية للأساتذة (مرة واحدة) — تُنشأ فقط إذا لم يكن هناك رمز رئيسي
        # مضبوط في البيئة (حتى يتمكّن المشرف من الدخول عند أول تشغيل بدون رموز).
        # عندما يكون MASTER_PASSCODE مضبوطاً فلا تُنشأ أي رموز تلقائياً:
        # صاحب الرمز الرئيسي وحده يولّد رموز الأساتذة من /passcode/new.
        masters_configured = bool(master_codes())
        if not masters_configured and db.query(Passcode).filter(Passcode.is_master == False).count() == 0:  # noqa: E712
            codes = [secrets.token_urlsafe(6) for _ in range(3)]
            for code in codes:
                db.add(Passcode(code=code))
            db.commit()
            print("🔑 رموز دخول أولية (مرة واحدة): " + " | ".join(codes))
    finally:
        db.close()


app = create_app()
