"""صفحات الويب الأساسية: الرئيسية، لوحة الأساتذة، العرض، التعديل، الحذف"""
from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session, joinedload

from ..core.config import templates
from ..core.security import is_logged_in, login_required_redirect
from ..models import Guide, Lesson, Specialization, Subject, get_db

router = APIRouter(tags=["web"])


@router.get("/")
def home(request: Request):
    if is_logged_in(request):
        return RedirectResponse("/dashboard", status_code=302)
    return RedirectResponse("/login", status_code=302)


# ===== لوحة الأساتذة =====

@router.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request, db: Session = Depends(get_db)):
    """لوحة الأساتذة — الرئيسية"""
    if not is_logged_in(request):
        return login_required_redirect()
    # joinedload: تحميل المادة والتخصص مع الدليل/الدرس في استعلام واحد (بدل N+1)
    guide_opts = joinedload(Guide.subject).joinedload(Subject.specialization)
    lesson_opts = joinedload(Lesson.subject).joinedload(Subject.specialization)
    guides = db.query(Guide).options(guide_opts).order_by(Guide.order.desc(), Guide.created_at.desc()).all()
    lessons = db.query(Lesson).options(lesson_opts).order_by(Lesson.order.desc(), Lesson.created_at.desc()).all()
    specs = db.query(Specialization).order_by(Specialization.name).all()
    subjects = db.query(Subject).order_by(Subject.name).all()
    return templates.TemplateResponse(request, "dashboard.html", {
        "db": db, "guides": guides, "lessons": lessons, "active": "dashboard",
        "specs": specs, "subjects": subjects,
    })


# ===== عرض المحتوى =====

@router.get("/view/guide/{id}", response_class=HTMLResponse)
def view_guide(request: Request, id: int, db: Session = Depends(get_db)):
    if not is_logged_in(request):
        return login_required_redirect()
    guide = (db.query(Guide)
             .options(joinedload(Guide.subject).joinedload(Subject.specialization))
             .filter(Guide.id == id).first())
    if not guide:
        return templates.TemplateResponse(request, "error.html", {"message": "الدليل غير موجود"}, status_code=404)
    return templates.TemplateResponse(request, "view_guide.html", {
        "db": db, "guide": guide, "subject": guide.subject, "spec": guide.subject.specialization,
        "active": "dashboard",
    })


@router.get("/view/lesson/{id}", response_class=HTMLResponse)
def view_lesson(request: Request, id: int, db: Session = Depends(get_db)):
    if not is_logged_in(request):
        return login_required_redirect()
    lesson = (db.query(Lesson)
              .options(joinedload(Lesson.subject).joinedload(Subject.specialization))
              .filter(Lesson.id == id).first())
    if not lesson:
        return templates.TemplateResponse(request, "error.html", {"message": "الدرس غير موجود"}, status_code=404)
    return templates.TemplateResponse(request, "view_lesson.html", {
        "db": db, "lesson": lesson, "subject": lesson.subject, "spec": lesson.subject.specialization,
        "active": "dashboard",
    })


# ===== تعديل المحتوى =====

@router.get("/edit/guide/{id}", response_class=HTMLResponse)
def edit_guide_form(request: Request, id: int, db: Session = Depends(get_db)):
    if not is_logged_in(request):
        return login_required_redirect()
    guide = db.query(Guide).filter(Guide.id == id).first()
    if not guide:
        return templates.TemplateResponse(request, "error.html", {"message": "الدليل غير موجود"}, status_code=404)
    return templates.TemplateResponse(request, "edit_content.html", {
        "db": db, "kind": "guide", "item": guide,
        "subject": guide.subject, "spec": guide.subject.specialization, "active": "dashboard",
    })


@router.post("/edit/guide/{id}", response_class=HTMLResponse)
def edit_guide(request: Request, id: int, db: Session = Depends(get_db),
               title: str = Form(...), content: str = Form("")):
    if not is_logged_in(request):
        return login_required_redirect()
    guide = db.query(Guide).filter(Guide.id == id).first()
    if not guide:
        return templates.TemplateResponse(request, "error.html", {"message": "الدليل غير موجود"}, status_code=404)
    guide.title = title.strip() if title.strip() else guide.title
    guide.content = content
    db.commit()
    return RedirectResponse("/view/guide/" + str(id), status_code=302)


@router.get("/edit/lesson/{id}", response_class=HTMLResponse)
def edit_lesson_form(request: Request, id: int, db: Session = Depends(get_db)):
    if not is_logged_in(request):
        return login_required_redirect()
    lesson = db.query(Lesson).filter(Lesson.id == id).first()
    if not lesson:
        return templates.TemplateResponse(request, "error.html", {"message": "الدرس غير موجود"}, status_code=404)
    return templates.TemplateResponse(request, "edit_content.html", {
        "db": db, "kind": "lesson", "item": lesson,
        "subject": lesson.subject, "spec": lesson.subject.specialization, "active": "dashboard",
    })


@router.post("/edit/lesson/{id}", response_class=HTMLResponse)
def edit_lesson(request: Request, id: int, db: Session = Depends(get_db),
                title: str = Form(...), content: str = Form("")):
    if not is_logged_in(request):
        return login_required_redirect()
    lesson = db.query(Lesson).filter(Lesson.id == id).first()
    if not lesson:
        return templates.TemplateResponse(request, "error.html", {"message": "الدرس غير موجود"}, status_code=404)
    lesson.title = title.strip() if title.strip() else lesson.title
    lesson.content = content
    db.commit()
    return RedirectResponse("/view/lesson/" + str(id), status_code=302)


# ===== صفحة تأكيد الحذف =====

@router.get("/delete/{kind}/{id}", response_class=HTMLResponse)
def delete_confirm(request: Request, kind: str, id: int, db: Session = Depends(get_db)):
    if not is_logged_in(request):
        return login_required_redirect()
    if kind == "guide":
        item = db.query(Guide).filter(Guide.id == id).first()
        label = "الدليل"
    else:
        item = db.query(Lesson).filter(Lesson.id == id).first()
        label = "الدرس"
    if not item:
        return templates.TemplateResponse(request, "error.html", {"message": f"{label} غير موجود"}, status_code=404)
    return templates.TemplateResponse(request, "delete_confirm.html", {
        "db": db, "kind": kind, "item": item, "label": label, "active": "dashboard",
    })


# ===== حذف المحتوى =====

@router.post("/delete/guide/{id}")
def delete_guide(request: Request, id: int, db: Session = Depends(get_db)):
    if not is_logged_in(request):
        return login_required_redirect()
    guide = db.query(Guide).filter(Guide.id == id).first()
    if guide:
        db.delete(guide)
        db.commit()
    return RedirectResponse("/dashboard", status_code=302)


@router.post("/delete/lesson/{id}")
def delete_lesson(request: Request, id: int, db: Session = Depends(get_db)):
    if not is_logged_in(request):
        return login_required_redirect()
    lesson = db.query(Lesson).filter(Lesson.id == id).first()
    if lesson:
        db.delete(lesson)
        db.commit()
    return RedirectResponse("/dashboard", status_code=302)
