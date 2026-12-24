"""مساعدات الجلسة والصلاحيات (auth helpers) — تُستعمل من كل المسارات."""
from fastapi import Request
from fastapi.responses import RedirectResponse


def is_logged_in(request: Request) -> bool:
    """هل الجلسة مسجّلة الدخول؟"""
    return bool(request.session.get("logged_in"))


def is_master(request: Request) -> bool:
    """هل صاحب الجلسة دخل برمز رئيسي؟"""
    return bool(request.session.get("is_master"))


def is_owner(request: Request) -> bool:
    """هل صاحب الجلسة هو صاحب الرمز الرئيسي hamozo28 (وحده ينشئ رموزاً)؟"""
    return bool(request.session.get("is_owner"))


def login_required_redirect() -> RedirectResponse:
    """إعادة توجيه موحّدة إلى صفحة الدخول"""
    return RedirectResponse("/login", status_code=302)


def owner_required_redirect() -> RedirectResponse:
    """إعادة توجيه موحّدة عند محاولة غير المالك إنشاء/عرض الرموز"""
    return RedirectResponse("/dashboard?err=notmaster", status_code=302)
