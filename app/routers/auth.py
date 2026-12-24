"""مسارات الدخول والرموز: /login، /logout، /passcode/new، /passcodes"""
import hmac
import secrets
from datetime import datetime

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from ..core import ratelimit
from ..core.config import master_codes, owner_codes, templates
from ..core.security import is_logged_in, is_owner, login_required_redirect, owner_required_redirect
from ..models import Passcode, get_db

# طول الرمز الجديد (bytes) — token_urlsafe(8) يعطي 11 حرفاً عشوائياً ≈ 64 بت
_NEW_CODE_BYTES = 8


def _is_master_code(code: str) -> bool:
    """
    مقارنة آمنة زمنياً مع كل الرموز الرئيسية (بلا خروج مبكّر) — تمنع
    استغلال فروق التوقيت في تخمين الرمز.
    """
    if not code:
        return False
    matched = False
    for candidate in master_codes():
        if hmac.compare_digest(code.encode("utf-8"), candidate.encode("utf-8")):
            matched = True
    return matched


def _too_many_attempts(request: Request, retry_after: int):
    """صفحة الدخول مع رسالة حجب مؤقّت (HTTP 429)"""
    minutes = max(1, (retry_after + 59) // 60)
    response = templates.TemplateResponse(request, "login.html", {
        "active": "login",
        "error": f"⛔ محاولات خاطئة كثيرة — أعد المحاولة بعد {minutes} دقيقة",
    }, status_code=429)
    response.headers["Retry-After"] = str(retry_after)
    return response


router = APIRouter(tags=["auth"])


@router.get("/login", response_class=HTMLResponse)
def login_form(request: Request):
    if is_logged_in(request):
        return RedirectResponse("/dashboard", status_code=302)
    return templates.TemplateResponse(request, "login.html", {"active": "login"})


@router.post("/login", response_class=HTMLResponse)
def login(request: Request, code: str = Form(...), db: Session = Depends(get_db)):
    """تسجيل الدخول — الرمز الرئيسي دائم، الرموز العادية مرة واحدة (مع حماية من التخمين)"""
    code = code.strip()
    client = ratelimit.client_key(request)

    blocked = ratelimit.blocked_for(client)
    if blocked:
        return _too_many_attempts(request, blocked)

    # التحقق من الرمز الرئيسي أولاً (دائم — لا يُستهلك ولا يحتاج وجوده في القاعدة)
    if _is_master_code(code):
        ratelimit.reset(client)
        request.session.clear()  # منع تثبيت الجلسة (session fixation)
        request.session["logged_in"] = True
        request.session["is_master"] = True
        request.session["is_owner"] = any(
            hmac.compare_digest(code.encode("utf-8"), owner.encode("utf-8")) for owner in owner_codes()
        )
        return RedirectResponse("/dashboard", status_code=302)

    # الرمز العادي (مرة واحدة) — تحديث ذرّي يمنع استعمال الرمز مرّتين بالتزامن
    consumed = (
        db.query(Passcode)
        .filter(Passcode.code == code, Passcode.used == False, Passcode.is_master == False)  # noqa: E712
        .update({"used": True, "used_at": datetime.utcnow()}, synchronize_session=False)
    )
    db.commit()
    if consumed:
        ratelimit.reset(client)
        request.session.clear()
        request.session["logged_in"] = True
        request.session["is_master"] = False
        request.session["is_owner"] = False
        return RedirectResponse("/dashboard", status_code=302)

    ratelimit.record_failure(client)
    return templates.TemplateResponse(request, "login.html", {
        "active": "login", "error": "رمز الدخول غير صحيح أو تم استخدامه بالفعل"
    })


@router.get("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/login", status_code=302)


@router.post("/passcode/new")
def new_passcode(request: Request, db: Session = Depends(get_db)):
    """إنشاء رمز دخول جديد — فقط لصاحب الرمز الرئيسي (OWNER_PASSCODE / MASTER_PASSCODE)"""
    if not is_logged_in(request):
        return login_required_redirect()
    if not is_owner(request):
        return owner_required_redirect()
    code = secrets.token_urlsafe(_NEW_CODE_BYTES)
    db.add(Passcode(code=code, is_master=False))
    db.commit()
    return RedirectResponse("/dashboard?newcode=" + code, status_code=302)


@router.get("/passcodes", response_class=HTMLResponse)
def list_passcodes(request: Request, db: Session = Depends(get_db)):
    """عرض رموز الدخول غير المستخدمة — فقط لصاحب الرمز الرئيسي"""
    if not is_logged_in(request):
        return login_required_redirect()
    if not is_owner(request):
        return owner_required_redirect()
    codes = db.query(Passcode).filter(
        Passcode.used == False, Passcode.is_master == False  # noqa: E712
    ).order_by(Passcode.created_at.desc()).all()
    return templates.TemplateResponse(request, "passcodes.html", {
        "db": db, "codes": codes, "active": "dashboard",
    })
