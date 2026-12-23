"""
تطبيق dalili — تطبيق تعليمي للأساتذة (التكوين المهني)
الأساتذة يختارون: دليل أو درس، ويدخلون التخصص + المادة فقط،
والذكاء الاصطناعي يولد المحتوى كاملاً.
الدخول يتطلب رمز دخول مرة واحدة.
تقنية: FastAPI
"""
import secrets
from datetime import datetime
from dotenv import load_dotenv
load_dotenv()
from fastapi import FastAPI, Request, Depends, Form
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
import os

from .database import SessionLocal, run_migrations
from .session_mw import AdaptiveSessionMiddleware
from .models import Specialization, Subject, Guide, Lesson, Passcode, ExtractedProgram, init_db, get_db
from .slugs import get_or_create_specialization, get_or_create_subject

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
templates = Jinja2Templates(directory=os.path.join(BASE_DIR, "templates"))

# الرمز الرئيسي الدائم — يعمل دائماً ولا يُستهلك
DEFAULT_MASTER_PASSCODE = "hamozo28"
# صاحب هذا الرمز وحده يمكنه توليد رموز دخول إضافية للأساتذة
OWNER_CODE = "hamozo28"


def master_codes() -> set:
    """الرموز الرئيسية المقبولة: hamozo28 دائماً + ما هو مضبوط في البيئة"""
    codes = {DEFAULT_MASTER_PASSCODE}
    raw = ",".join([
        os.environ.get("MASTER_PASSCODE", ""),
        os.environ.get("INITIAL_PASSCODE", ""),
    ])
    for c in raw.split(","):
        c = c.strip()
        if c:
            codes.add(c)
    return codes


app = FastAPI(title="dalili — التكوين المهني")
# كوكي الجلسة يتكيّف تلقائياً: SameSite=None+Secure على HTTPS (Vercel / معاينة e2b داخل iframe)
app.add_middleware(AdaptiveSessionMiddleware, secret_key=os.environ.get("SECRET_KEY", "dalili-default-secret"))
app.mount("/static", StaticFiles(directory=os.path.join(BASE_DIR, "static")), name="static")


@app.on_event("startup")
def startup():
    try:
        init_db()
        run_migrations()
        _seed_passcodes()
    except Exception as e:
        print(f"⚠️ Database warning: {e}")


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


_db_ready = False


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
        # رموز أولية للأساتذة (مرة واحدة) — فقط إذا لا يوجد أي رمز عادي
        if db.query(Passcode).filter(Passcode.is_master == False).count() == 0:
            for _ in range(3):
                db.add(Passcode(code=secrets.token_urlsafe(6)))
            db.commit()
            print("🔑 رموز دخول أولية تم إنشاؤها")
    finally:
        db.close()


# ===== التحقق من الدخول =====
def require_login(request: Request):
    if not request.session.get("logged_in"):
        return None
    return request.session


def is_logged_in(request: Request):
    return bool(request.session.get("logged_in"))


# ===== الصفحات =====

@app.middleware("http")
async def _ensure_db_middleware(request: Request, call_next):
    _ensure_db_ready()
    return await call_next(request)


@app.get("/api/status")
def api_status():
    """تشخيص الاتصالات: قاعدة البيانات + Gemini"""
    from .ai_api import ai_status
    from .database import db_backend
    return {
        "app": "dalili",
        "database": {"backend": db_backend(), "connected": True},
        "ai": ai_status(),
    }


@app.get("/api/status/ai")
def api_status_ai():
    """فحص حقيقي لاتصال Gemini (نداء صغير)"""
    from .ai_api import check_connection
    return check_connection()


# ===== تطبيق ويب تقدّمي (PWA) — للهاتف والحاسوب =====

@app.get("/manifest.webmanifest")
def pwa_manifest():
    """ملف تعريف التطبيق (PWA) — يسمح بتثبيته على الهاتف والحاسوب"""
    return FileResponse(
        os.path.join(BASE_DIR, "static", "manifest.webmanifest"),
        media_type="application/manifest+json",
    )


@app.get("/sw.js")
def pwa_service_worker():
    """Service Worker — يُقدَّم من الجذر ليتحكّم في كل الصفحات"""
    resp = FileResponse(
        os.path.join(BASE_DIR, "static", "sw.js"),
        media_type="application/javascript",
    )
    resp.headers["Service-Worker-Allowed"] = "/"
    resp.headers["Cache-Control"] = "no-cache"
    return resp


@app.get("/offline", response_class=HTMLResponse)
def offline_page(request: Request):
    """صفحة بديلة تُعرض عند انقطاع الإنترنت (يخزّنها الـ Service Worker)"""
    return templates.TemplateResponse(request, "offline.html", {})


@app.get("/", response_class="HTML")
def home(request: Request):
    if is_logged_in(request):
        return RedirectResponse("/dashboard", status_code=302)
    return RedirectResponse("/login", status_code=302)


@app.get("/login", response_class="HTML")
def login_form(request: Request):
    if is_logged_in(request):
        return RedirectResponse("/dashboard", status_code=302)
    return templates.TemplateResponse(request, "login.html", {"active": "login"})


@app.post("/login", response_class="HTML")
def login(request: Request, code: str = Form(...), db: Session = Depends(get_db)):
    """تسجيل الدخول — الرمز الرئيسي دائم، الرموز العادية مرة واحدة"""
    code = code.strip()

    # التحقق من الرمز الرئيسي أولاً (دائم — لا يُستهلك ولا يحتاج وجوده في القاعدة)
    if code and code in master_codes():
        request.session["logged_in"] = True
        request.session["is_master"] = True
        request.session["is_owner"] = (code == OWNER_CODE)
        return RedirectResponse("/dashboard", status_code=302)

    # الرمز العادي (مرة واحدة)
    pc = db.query(Passcode).filter(Passcode.code == code, Passcode.used == False, Passcode.is_master == False).first()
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


@app.get("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/login", status_code=302)


# ===== لوحة الأساتذة =====

@app.get("/dashboard", response_class="HTML")
def dashboard(request: Request, db: Session = Depends(get_db)):
    """لوحة الأساتذة — الرئيسية"""
    if not is_logged_in(request):
        return RedirectResponse("/login", status_code=302)
    guides = db.query(Guide).order_by(Guide.order.desc(), Guide.created_at.desc()).all()
    lessons = db.query(Lesson).order_by(Lesson.order.desc(), Lesson.created_at.desc()).all()
    specs = db.query(Specialization).order_by(Specialization.name).all()
    subjects = db.query(Subject).order_by(Subject.name).all()
    return templates.TemplateResponse(request, "dashboard.html", {
        "db": db, "guides": guides, "lessons": lessons, "active": "dashboard",
        "specs": specs, "subjects": subjects,
    })


@app.post("/generate", response_class="HTML")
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
        return RedirectResponse("/login", status_code=302)

    from .ai_generator import generate_guide_ex, generate_lesson_ex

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
    return RedirectResponse(f"/dashboard?ok=generated&type={kind}&src={src}&title={title}&id={item_id}", status_code=302)


@app.post("/passcode/new")
def new_passcode(request: Request, db: Session = Depends(get_db)):
    """إنشاء رمز دخول جديد — فقط لصاحب الرمز hamozo28"""
    if not is_logged_in(request):
        return RedirectResponse("/login", status_code=302)
    if not request.session.get("is_owner"):
        return RedirectResponse("/dashboard?err=notmaster", status_code=302)
    code = secrets.token_urlsafe(6)
    db.add(Passcode(code=code, is_master=False))
    db.commit()
    return RedirectResponse("/dashboard?newcode=" + code, status_code=302)


@app.get("/passcodes", response_class="HTML")
def list_passcodes(request: Request, db: Session = Depends(get_db)):
    """عرض رموز الدخول غير المستخدمة — فقط لصاحب الرمز hamozo28"""
    if not is_logged_in(request):
        return RedirectResponse("/login", status_code=302)
    if not request.session.get("is_owner"):
        return RedirectResponse("/dashboard?err=notmaster", status_code=302)
    codes = db.query(Passcode).filter(Passcode.used == False, Passcode.is_master == False).order_by(Passcode.created_at.desc()).all()
    return templates.TemplateResponse(request, "passcodes.html", {
        "db": db, "codes": codes, "active": "dashboard",
    })


# ===== عرض المحتوى =====

@app.get("/view/guide/{id}", response_class="HTML")
def view_guide(request: Request, id: int, db: Session = Depends(get_db)):
    if not is_logged_in(request):
        return RedirectResponse("/login", status_code=302)
    guide = db.query(Guide).filter(Guide.id == id).first()
    if not guide:
        return templates.TemplateResponse(request, "error.html", {"message": "الدليل غير موجود"}, status_code=404)
    return templates.TemplateResponse(request, "view_guide.html", {
        "db": db, "guide": guide, "subject": guide.subject, "spec": guide.subject.specialization,
        "active": "dashboard",
    })


@app.get("/view/lesson/{id}", response_class="HTML")
def view_lesson(request: Request, id: int, db: Session = Depends(get_db)):
    if not is_logged_in(request):
        return RedirectResponse("/login", status_code=302)
    lesson = db.query(Lesson).filter(Lesson.id == id).first()
    if not lesson:
        return templates.TemplateResponse(request, "error.html", {"message": "الدرس غير موجود"}, status_code=404)
    return templates.TemplateResponse(request, "view_lesson.html", {
        "db": db, "lesson": lesson, "subject": lesson.subject, "spec": lesson.subject.specialization,
        "active": "dashboard",
    })


@app.get("/api/specializations")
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


# ===== تعديل المحتوى =====

@app.get("/edit/guide/{id}", response_class="HTML")
def edit_guide_form(request: Request, id: int, db: Session = Depends(get_db)):
    if not is_logged_in(request):
        return RedirectResponse("/login", status_code=302)
    guide = db.query(Guide).filter(Guide.id == id).first()
    if not guide:
        return templates.TemplateResponse(request, "error.html", {"message": "الدليل غير موجود"}, status_code=404)
    return templates.TemplateResponse(request, "edit_content.html", {
        "db": db, "kind": "guide", "item": guide,
        "subject": guide.subject, "spec": guide.subject.specialization, "active": "dashboard",
    })


@app.post("/edit/guide/{id}", response_class="HTML")
def edit_guide(request: Request, id: int, db: Session = Depends(get_db),
               title: str = Form(...), content: str = Form("")):
    if not is_logged_in(request):
        return RedirectResponse("/login", status_code=302)
    guide = db.query(Guide).filter(Guide.id == id).first()
    if not guide:
        return templates.TemplateResponse(request, "error.html", {"message": "الدليل غير موجود"}, status_code=404)
    guide.title = title.strip() if title.strip() else guide.title
    guide.content = content
    db.commit()
    return RedirectResponse("/view/guide/" + str(id), status_code=302)


@app.get("/edit/lesson/{id}", response_class="HTML")
def edit_lesson_form(request: Request, id: int, db: Session = Depends(get_db)):
    if not is_logged_in(request):
        return RedirectResponse("/login", status_code=302)
    lesson = db.query(Lesson).filter(Lesson.id == id).first()
    if not lesson:
        return templates.TemplateResponse(request, "error.html", {"message": "الدرس غير موجود"}, status_code=404)
    return templates.TemplateResponse(request, "edit_content.html", {
        "db": db, "kind": "lesson", "item": lesson,
        "subject": lesson.subject, "spec": lesson.subject.specialization, "active": "dashboard",
    })


@app.post("/edit/lesson/{id}", response_class="HTML")
def edit_lesson(request: Request, id: int, db: Session = Depends(get_db),
                title: str = Form(...), content: str = Form("")):
    if not is_logged_in(request):
        return RedirectResponse("/login", status_code=302)
    lesson = db.query(Lesson).filter(Lesson.id == id).first()
    if not lesson:
        return templates.TemplateResponse(request, "error.html", {"message": "الدرس غير موجود"}, status_code=404)
    lesson.title = title.strip() if title.strip() else lesson.title
    lesson.content = content
    db.commit()
    return RedirectResponse("/view/lesson/" + str(id), status_code=302)


# ===== حذف المحتوى =====

@app.post("/delete/guide/{id}")
def delete_guide(request: Request, id: int, db: Session = Depends(get_db)):
    if not is_logged_in(request):
        return RedirectResponse("/login", status_code=302)
    guide = db.query(Guide).filter(Guide.id == id).first()
    if guide:
        db.delete(guide)
        db.commit()
    return RedirectResponse("/dashboard", status_code=302)


@app.post("/delete/lesson/{id}")
def delete_lesson(request: Request, id: int, db: Session = Depends(get_db)):
    if not is_logged_in(request):
        return RedirectResponse("/login", status_code=302)
    lesson = db.query(Lesson).filter(Lesson.id == id).first()
    if lesson:
        db.delete(lesson)
        db.commit()
    return RedirectResponse("/dashboard", status_code=302)


# ===== صفحة حذف =====

@app.get("/delete/{kind}/{id}", response_class="HTML")
def delete_confirm(request: Request, kind: str, id: int, db: Session = Depends(get_db)):
    if not is_logged_in(request):
        return RedirectResponse("/login", status_code=302)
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


# ===== توليد الدليل من ملف البرنامج (3 مراحل) =====

@app.post("/generate/upload-file")
async def generate_upload_file(request: Request, db: Session = Depends(get_db)):
    """رفع ملف برنامج التخصص — المرحلة 1"""
    if not is_logged_in(request):
        return RedirectResponse("/login", status_code=302)

    form = await request.form()
    kind = str(form.get("kind") or "guide").strip().lower()
    if kind not in ("guide", "lesson"):
        kind = "guide"
    upload = form.get("file")
    if not upload or not hasattr(upload, "read"):
        return RedirectResponse("/dashboard?err=nofile", status_code=302)

    filename = getattr(upload, "filename", "unknown")
    file_bytes = await upload.read()

    if len(file_bytes) > 10 * 1024 * 1024:  # 10MB max
        return RedirectResponse("/dashboard?err=toolarge", status_code=302)

    # تحليل الملف
    try:
        from .file_parser import parse_uploaded_file
        text = parse_uploaded_file(file_bytes, filename)
    except Exception as e:
        return RedirectResponse(f"/dashboard?err=parse:{str(e)[:50]}", status_code=302)

    # استخراج التخصص والمواد بالذكاء الاصطناعي
    try:
        from .ai_api import extract_specialization_and_subjects
        result = extract_specialization_and_subjects(text)
    except Exception as e:
        # محاولة الاستخراج بالـ regex ك fallback
        result = _extract_with_regex(text)

    if not result or not result.get("subjects"):
        return RedirectResponse("/dashboard?err=noextract", status_code=302)

    # حفظ نتيجة الاستخراج
    import json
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


@app.get("/generate/confirm/{ep_id}", response_class="HTML")
def generate_confirm_form(request: Request, ep_id: int, db: Session = Depends(get_db)):
    """المرحلة 1: صفحة تأكيد التخصص المستخرج"""
    if not is_logged_in(request):
        return RedirectResponse("/login", status_code=302)

    ep = db.query(ExtractedProgram).filter(ExtractedProgram.id == ep_id).first()
    if not ep:
        return templates.TemplateResponse(request, "error.html", {"message": "البرنامج غير موجود"}, status_code=404)

    import json
    subjects = json.loads(ep.subjects_json)

    return templates.TemplateResponse(request, "confirm_specialization.html", {
        "db": db, "ep": ep, "subjects": subjects, "kind": ep.kind or "guide", "active": "dashboard",
    })


@app.post("/generate/confirm/{ep_id}")
async def generate_confirm(request: Request, ep_id: int):
    """المرحلة 1: تأكيد التخصص والتوجه لاختيار المادة"""
    if not is_logged_in(request):
        return RedirectResponse("/login", status_code=302)

    form = await request.form()
    action = form.get("action", "confirm")

    if action == "confirm":
        return RedirectResponse(f"/generate/subject/{ep_id}", status_code=302)
    elif action == "reupload":
        request.session.pop("extracted_id", None)
        return RedirectResponse("/dashboard", status_code=302)

    return RedirectResponse(f"/generate/confirm/{ep_id}", status_code=302)


@app.get("/generate/subject/{ep_id}", response_class="HTML")
def generate_subject_form(request: Request, ep_id: int, db: Session = Depends(get_db)):
    """المرحلة 2: اختيار المادة من القائمة"""
    if not is_logged_in(request):
        return RedirectResponse("/login", status_code=302)

    ep = db.query(ExtractedProgram).filter(ExtractedProgram.id == ep_id).first()
    if not ep:
        return templates.TemplateResponse(request, "error.html", {"message": "البرنامج غير موجود"}, status_code=404)

    import json
    subjects = json.loads(ep.subjects_json)

    return templates.TemplateResponse(request, "select_subject.html", {
        "db": db, "ep": ep, "subjects": subjects, "kind": ep.kind or "guide", "active": "dashboard",
    })


@app.post("/generate/subject/{ep_id}")
async def generate_subject(request: Request, ep_id: int, db: Session = Depends(get_db)):
    """المرحلة 2: توليد الدليل بناءً على المادة المختارة"""
    if not is_logged_in(request):
        return RedirectResponse("/login", status_code=302)

    ep = db.query(ExtractedProgram).filter(ExtractedProgram.id == ep_id).first()
    if not ep:
        return templates.TemplateResponse(request, "error.html", {"message": "البرنامج غير موجود"}, status_code=404)

    import json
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
    from .ai_generator import generate_guide_ex, generate_lesson_ex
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
