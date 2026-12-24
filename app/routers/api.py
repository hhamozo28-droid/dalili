"""مسارات JSON للتشخيص والاستعلام: /api/status، /api/status/ai، /api/specializations"""
import os
import time

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session, selectinload

from ..models import Specialization, Subject, get_db

router = APIRouter(prefix="/api", tags=["api"])

# تخزين مؤقّت داخل العملية لقائمة التخصصات (يقلّل استعلامات قاعدة البيانات على كل تحميل للوحة)
_SPECS_CACHE: dict = {"value": None, "ts": 0.0}


def _cache_ttl() -> int:
    try:
        return max(0, int(os.environ.get("API_CACHE_TTL") or 20))
    except ValueError:
        return 20


def clear_specializations_cache() -> None:
    """إبطال التخزين المؤقّت (يُستدعى بعد التوليد/الحذف إن رغبت)"""
    _SPECS_CACHE["value"] = None
    _SPECS_CACHE["ts"] = 0.0


@router.get("/status")
def api_status(response: Response):
    """تشخيص الاتصالات: قاعدة البيانات + مزوّدو الذكاء الاصطناعي"""
    from ..ai_api import ai_status
    from ..database import db_backend
    response.headers["Cache-Control"] = "no-store"
    return {
        "app": "dalili",
        "database": {"backend": db_backend(), "connected": True},
        "ai": ai_status(),
    }


@router.get("/status/ai")
def api_status_ai(response: Response):
    """فحص حقيقي لأول مزوّد ذكاء اصطناعي متاح (نداء صغير)"""
    from ..ai_api import check_connection
    response.headers["Cache-Control"] = "no-store"
    return check_connection()


@router.get("/specializations")
def api_specializations(response: Response, fresh: bool = False, db: Session = Depends(get_db)):
    """قائمة التخصصات مع موادّها وأعداد الأدلة والدروس (مع تخزين مؤقّت قصير)"""
    response.headers["Cache-Control"] = f"public, max-age={_cache_ttl()}"
    ttl = _cache_ttl()
    now = time.time()
    if not fresh and _SPECS_CACHE["value"] is not None and ttl and (now - _SPECS_CACHE["ts"]) < ttl:
        return _SPECS_CACHE["value"]

    specs = (
        db.query(Specialization)
        .options(selectinload(Specialization.subjects).selectinload(Subject.guides),
                 selectinload(Specialization.subjects).selectinload(Subject.lessons))
        .order_by(Specialization.order, Specialization.name)
        .all()
    )
    data = [
        {
            "id": s.id,
            "name": s.name,
            "slug": s.slug,
            "description": s.description,
            "subjects": [
                {
                    "id": sub.id,
                    "name": sub.name,
                    "guides": len(sub.guides),
                    "lessons": len(sub.lessons),
                }
                for sub in s.subjects
            ],
        }
        for s in specs
    ]
    _SPECS_CACHE["value"] = data
    _SPECS_CACHE["ts"] = now
    return data
