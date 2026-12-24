"""مسارات الدخول والرموز: /login، /logout، /passcode/new، /passcodes"""
import secrets
from datetime import datetime

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from ..core.config import master_codes, owner_codes, templates
from ..core.security import is_logged_in, is_owner, login_required_redirect, owner_required_redirect
from ..models import Passcode, get_db

router = APIRouter(tags=["auth"])


@router.get("/login", response_class=HTMLResponse)
def login_form(request: Request):
    if is_logged_in(request):
        return RedirectResponse("/dashboard", status_code=302)
    return templates.TemplateResponse(request, "login.html", {"active": "login"})


@router.post("/login", response_class=HTMLResponse)
def login(request: Request, code: str = Form(...), db: Session = Depends(get_db)):
    """تسجيل الدخول — الرمز الرئيسي دائم، الرموز العادية مرة واحدة"""
    code = code.strip()

    # التحقق من الرمز الرئيسي أولاً (دائم — لا يُستهلك ولا يحتاج وجوده في القاعدة)
    if code and code in master_codes():
        request.session["logged_in"] = True
        request.session["is_master"] = True
        request.session["is_owner"] = (code in owner_codes())
        return RedirectResponse("/dashboard", status_code=302)

    # الرمز العادي (مرة واحدة)
    pc = db.query(Passcode).filter(
        Passcode.code == code, Passcode.used == False, Passcode.is_master == False  # noqa: E712
    ).first()
    if pc:
        pc.used = True
        pc.used_at = datetime.utcnow()
        db.commit()
        request.session["logged_in"] = True
        request.session["is_master"] = False
        request.session["is_owner"] = False
        return RedirectResponse("/dashboard", status_code=302)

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
    code = secrets.token_urlsafe(6)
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
