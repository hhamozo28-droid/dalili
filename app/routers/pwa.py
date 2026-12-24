"""مسارات تطبيق الويب التقدّمي (PWA): manifest، service worker، صفحة عدم الاتصال"""
from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, HTMLResponse

from ..core.config import STATIC_DIR, templates

router = APIRouter(tags=["pwa"])


@router.get("/manifest.webmanifest")
def pwa_manifest():
    """ملف تعريف التطبيق (PWA) — يسمح بتثبيته على الهاتف والحاسوب"""
    return FileResponse(
        STATIC_DIR / "manifest.webmanifest",
        media_type="application/manifest+json",
    )


@router.get("/sw.js")
def pwa_service_worker():
    """Service Worker — يُقدَّم من الجذر ليتحكّم في كل الصفحات"""
    resp = FileResponse(
        STATIC_DIR / "sw.js",
        media_type="application/javascript",
    )
    resp.headers["Service-Worker-Allowed"] = "/"
    resp.headers["Cache-Control"] = "no-cache"
    return resp


@router.get("/offline", response_class=HTMLResponse)
def offline_page(request: Request):
    """صفحة بديلة تُعرض عند انقطاع الإنترنت (يخزّنها الـ Service Worker)"""
    return templates.TemplateResponse(request, "offline.html", {})
