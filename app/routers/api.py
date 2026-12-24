"""مسارات JSON للتشخيص والاستعلام: /api/status، /api/status/ai، /api/specializations"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..models import Specialization, get_db

router = APIRouter(prefix="/api", tags=["api"])


@router.get("/status")
def api_status():
    """تشخيص الاتصالات: قاعدة البيانات + Gemini"""
    from ..ai_api import ai_status
    from ..database import db_backend
    return {
        "app": "dalili",
        "database": {"backend": db_backend(), "connected": True},
        "ai": ai_status(),
    }


@router.get("/status/ai")
def api_status_ai():
    """فحص حقيقي لاتصال Gemini (نداء صغير)"""
    from ..ai_api import check_connection
    return check_connection()


@router.get("/specializations")
def api_specializations(db: Session = Depends(get_db)):
    """قائمة التخصصات مع موادّها وأعداد الأدلة والدروس — للاستعلام من أي واجهة"""
    specs = db.query(Specialization).order_by(Specialization.order, Specialization.name).all()
    return [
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
