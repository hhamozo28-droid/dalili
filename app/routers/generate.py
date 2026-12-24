"""مسارات التوليد بالذكاء الاصطناعي: /generate و /generate/upload-file و /generate/confirm و /generate/subject"""
import json

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from ..core.config import UPLOAD_MAX_BYTES, templates
from ..core.security import is_logged_in, login_required_redirect
from ..models import ExtractedProgram, Guide, Lesson, get_db
from ..slugs import get_or_create_specialization, get_or_create_subject

router = APIRouter(prefix="/generate", tags=["generate"])


@router.post("", response_class=HTMLResponse)
def generate(request: Request,
             kind: str = Form("guide"),        # "guide" أو "lesson"
             specialization: str = Form(""),
             subject_name: str = Form(""),
             db: Session = Depends(get_db)):
    """
    توليد دليل أو درس.
    الأستاذ يختار النوع ويدخل التخصص + المادة فقط.
    الذكاء الاصطناعي يولد المحتوى كاملاً.
    """
    if not is_logged_in(request):
        return login_required_redirect()

    from ..ai_generator import generate_guide_ex, generate_lesson_ex

    spec_name = specialization.strip()
    subj_name = subject_name.strip()
    if not spec_name or not subj_name:
        return RedirectResponse("/dashboard?err=missing", status_code=302)

    # العثور على التخصص أو إنشاؤه، ثم المادة داخل التخصص (أو إنشاؤها)
    spec = get_or_create_specialization(db, spec_name)
    subject = get_or_create_subject(db, spec, subj_name)

    # توليد المحتوى حسب الاختيار — يُخزَّن في مجلد الدليل أو مجلد الدروس
    if kind == "guide":
        title, content, src = generate_guide_ex(spec.name, subject.name)
        guide = Guide(subject_id=subject.id, title=title, content=content, generator=src,
                      order=len(db.query(Guide).filter(Guide.subject_id == subject.id).all()))
        db.add(guide)
        db.commit()
        item_id = guide.id
    else:
        title, content, src = generate_lesson_ex(spec.name, subject.name)
        lesson = Lesson(subject_id=subject.id, title=title, content=content, generator=src,
                        order=len(db.query(Lesson).filter(Lesson.subject_id == subject.id).all()))
        db.add(lesson)
        db.commit()
        item_id = lesson.id
    return RedirectResponse(f"/dashboard?ok=generated&type={kind}&src={src}&title={title}&id={item_id}",
                            status_code=302)


# ===== توليد الدليل من ملف البرنامج (3 مراحل) =====

@router.post("/upload-file")
async def generate_upload_file(request: Request, db: Session = Depends(get_db)):
    """رفع ملف برنامج التخصص — المرحلة 1"""
    if not is_logged_in(request):
        return login_required_redirect()

    form = await request.form()
    kind = str(form.get("kind") or "guide").strip().lower()
    if kind not in ("guide", "lesson"):
        kind = "guide"
    upload = form.get("file")
    if not upload or not hasattr(upload, "read"):
        return RedirectResponse("/dashboard?err=nofile", status_code=302)

    filename = getattr(upload, "filename", "unknown")
    file_bytes = await upload.read()

    if len(file_bytes) > UPLOAD_MAX_BYTES:
        return RedirectResponse("/dashboard?err=toolarge", status_code=302)

    # تحليل الملف
    try:
        from ..file_parser import parse_uploaded_file
        text = parse_uploaded_file(file_bytes, filename)
    except Exception as e:
        return RedirectResponse(f"/dashboard?err=parse:{str(e)[:50]}", status_code=302)

    # استخراج التخصص والمواد بالذكاء الاصطناعي
    try:
        from ..ai_api import extract_specialization_and_subjects
        result = extract_specialization_and_subjects(text)
    except Exception:
        # محاولة الاستخراج بالـ regex ك fallback
        result = _extract_with_regex(text)

    if not result or not result.get("subjects"):
        return RedirectResponse("/dashboard?err=noextract", status_code=302)

    # حفظ نتيجة الاستخراج
    ep = ExtractedProgram(
        specialization=result.get("specialization", "غير معروف"),
        subjects_json=json.dumps(result.get("subjects", []), ensure_ascii=False),
        source_filename=filename,
        kind=kind,
        used=False,
    )
    db.add(ep)
    db.commit()
    db.refresh(ep)

    # تخزين معرف الاستخراج في الجلسة
    request.session["extracted_id"] = ep.id

    return RedirectResponse(f"/generate/confirm/{ep.id}", status_code=302)


def _extract_with_regex(text: str) -> dict:
    """استخراج التخصص والمواد بالـ regex (بدون ذكاء اصطناعي)"""
    import re
    subjects = []

    # البحث عن مواد MQ و MC (مع أو بدون أرقام: MQ1, MC2, MQ, MC)
    for match in re.finditer(r'(MQ|MC)\d*\s*[:\-–]\s*(.+)', text, re.IGNORECASE):
        full_code = match.group(0)[:match.group(0).find(":")] if ":" in match.group(0) else match.group(0)[:match.group(0).find("-")] if "-" in match.group(0) else match.group(1)
        full_code = full_code.strip().upper()
        name = match.group(2).strip().split("\n")[0][:100]
        if name and len(name) > 2:
            subjects.append({
                "code": full_code,
                "name": name,
                "original_name": name,
            })

    # البحث عن التخصص (أنماط شائعة) — مع إزالة البادئة مثل «Spécialité:» أو «التخصص:»
    spec_match = re.search(r'([^\n]{0,60}?(?:MME|MMP|MMC|MMG|MMA|MMH|MMI|MMJ|MMK|MML|MMM)[^\n]{0,60})', text, re.IGNORECASE)
    specialization = spec_match.group(1).strip() if spec_match else "غير معروف"
    specialization = re.sub(
        r'^\s*(?:sp[ée]cialit[ée]|sp[ée]cialite|specialite|fili[èe]re|filiere|التخصص|تخصص|الشعبة|شعبة)\s*[:：\-]\s*',
        '', specialization, flags=re.IGNORECASE,
    ).strip()
    specialization = re.sub(r'\s{2,}', ' ', specialization)

    return {"specialization": specialization, "subjects": subjects}


@router.get("/confirm/{ep_id}", response_class=HTMLResponse)
def generate_confirm_form(request: Request, ep_id: int, db: Session = Depends(get_db)):
    """المرحلة 1: صفحة تأكيد التخصص المستخرج"""
    if not is_logged_in(request):
        return login_required_redirect()

    ep = db.query(ExtractedProgram).filter(ExtractedProgram.id == ep_id).first()
    if not ep:
        return templates.TemplateResponse(request, "error.html", {"message": "البرنامج غير موجود"}, status_code=404)

    subjects = json.loads(ep.subjects_json)

    return templates.TemplateResponse(request, "confirm_specialization.html", {
        "db": db, "ep": ep, "subjects": subjects, "kind": ep.kind or "guide", "active": "dashboard",
    })


@router.post("/confirm/{ep_id}")
async def generate_confirm(request: Request, ep_id: int):
    """المرحلة 1: تأكيد التخصص والتوجه لاختيار المادة"""
    if not is_logged_in(request):
        return login_required_redirect()

    form = await request.form()
    action = form.get("action", "confirm")

    if action == "confirm":
        return RedirectResponse(f"/generate/subject/{ep_id}", status_code=302)
    elif action == "reupload":
        request.session.pop("extracted_id", None)
        return RedirectResponse("/dashboard", status_code=302)

    return RedirectResponse(f"/generate/confirm/{ep_id}", status_code=302)


@router.get("/subject/{ep_id}", response_class=HTMLResponse)
def generate_subject_form(request: Request, ep_id: int, db: Session = Depends(get_db)):
    """المرحلة 2: اختيار المادة من القائمة"""
    if not is_logged_in(request):
        return login_required_redirect()

    ep = db.query(ExtractedProgram).filter(ExtractedProgram.id == ep_id).first()
    if not ep:
        return templates.TemplateResponse(request, "error.html", {"message": "البرنامج غير موجود"}, status_code=404)

    subjects = json.loads(ep.subjects_json)

    return templates.TemplateResponse(request, "select_subject.html", {
        "db": db, "ep": ep, "subjects": subjects, "kind": ep.kind or "guide", "active": "dashboard",
    })


@router.post("/subject/{ep_id}")
async def generate_subject(request: Request, ep_id: int, db: Session = Depends(get_db)):
    """المرحلة 2: توليد الدليل بناءً على المادة المختارة"""
    if not is_logged_in(request):
        return login_required_redirect()

    ep = db.query(ExtractedProgram).filter(ExtractedProgram.id == ep_id).first()
    if not ep:
        return templates.TemplateResponse(request, "error.html", {"message": "البرنامج غير موجود"}, status_code=404)

    subjects = json.loads(ep.subjects_json)
    form = await request.form()
    subject_code = form.get("subject_code", "")
    subject_name = ""
    for s in subjects:
        if s["code"] == subject_code:
            subject_name = s["name"]
            break

    if not subject_name:
        return RedirectResponse(f"/generate/subject/{ep_id}?err=nosubject", status_code=302)

    # المرحلة 2: التوليد وفق المنهجية (Gemini أو المولد المدمج)
    from ..ai_generator import generate_guide_ex, generate_lesson_ex
    spec_name = ep.specialization
    ep_kind = (ep.kind or "guide").lower()
    if ep_kind == "lesson":
        title, content, src = generate_lesson_ex(spec_name, subject_name)
    else:
        title, content, src = generate_guide_ex(spec_name, subject_name)

    # إنشاء/العثور على التخصص ثم المادة داخله
    spec = get_or_create_specialization(db, spec_name)
    subject = get_or_create_subject(db, spec, subject_name)

    # المرحلة 3: التخزين في المجلد المناسب (مجلد الدليل أو مجلد الدروس)
    if ep_kind == "lesson":
        item = Lesson(subject_id=subject.id, title=title, content=content, generator=src)
        db.add(item)
        db.flush()
        ep.used = True
        db.commit()
        return RedirectResponse(f"/view/lesson/{item.id}?ok=generated&src={src}", status_code=302)

    item = Guide(subject_id=subject.id, title=title, content=content, generator=src)
    db.add(item)
    db.flush()

    # حفظ البرنامج كمستخدم
    ep.used = True
    db.commit()

    return RedirectResponse(f"/view/guide/{item.id}?ok=generated&src={src}", status_code=302)
