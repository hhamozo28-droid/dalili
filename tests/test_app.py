"""
اختبارات أساسية لتطبيق dalili (pytest + TestClient)

تشغيل:
    pip install -r requirements-dev.txt
    FREE_AI_ENABLED=0 pytest -q

تستعمل قاعدة SQLite مؤقتة (DALILI_DATA_DIR) والمولد المدمج (بدون إنترنت).
"""
import os
import sys
import tempfile

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

# تهيئة البيئة قبل استيراد التطبيق
_TMP = tempfile.mkdtemp(prefix="dalili-test-")
os.environ["DALILI_DATA_DIR"] = _TMP
os.environ["FREE_AI_ENABLED"] = "0"
os.environ["GEMINI_API_KEY"] = ""
os.environ.pop("GITHUB_TOKEN", None)
os.environ.setdefault("SECRET_KEY", "test-secret-key")
# الرمز الرئيسي لم يعد مضمّناً في الكود — يُضبط عبر البيئة
os.environ["MASTER_PASSCODE"] = "hamozo28"
os.environ.pop("OWNER_PASSCODE", None)

from fastapi.testclient import TestClient  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Guide, Lesson, Passcode, Specialization, Subject  # noqa: E402

OWNER = "hamozo28"


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


def login_owner(client: TestClient) -> None:
    r = client.post("/login", data={"code": OWNER}, follow_redirects=False)
    assert r.status_code == 302 and r.headers["location"] == "/dashboard"


def test_home_redirects_to_login(client):
    r = client.get("/", follow_redirects=False)
    assert r.status_code == 302
    assert r.headers["location"] == "/login"


def test_dashboard_requires_login(client):
    r = client.get("/dashboard", follow_redirects=False)
    assert r.status_code == 302
    assert r.headers["location"] == "/login"


def test_login_wrong_code_shows_error(client):
    r = client.post("/login", data={"code": "nope"})
    assert r.status_code == 200
    assert "غير صحيح" in r.text


def test_owner_login_and_dashboard(client):
    login_owner(client)
    r = client.get("/dashboard")
    assert r.status_code == 200
    assert "لوحة الأساتذة" in r.text


def test_passcode_is_single_use(client):
    db = SessionLocal()
    pc = Passcode(code="one-time-test", is_master=False, used=False)
    db.add(pc)
    db.commit()
    db.close()

    r = client.post("/login", data={"code": "one-time-test"}, follow_redirects=False)
    assert r.status_code == 302 and r.headers["location"] == "/dashboard"

    # نفس الرمز من جلسة جديدة يجب أن يُرفض
    with TestClient(app) as other:
        r = other.post("/login", data={"code": "one-time-test"})
        assert r.status_code == 200
        assert "غير صحيح" in r.text


def test_owner_can_create_passcodes_but_teacher_cannot(client):
    login_owner(client)
    r = client.post("/passcode/new", follow_redirects=False)
    assert r.status_code == 302
    assert "newcode=" in r.headers["location"]
    assert client.get("/passcodes").status_code == 200

    # أستاذ عادي (رمز مرة واحدة) لا يمكنه إنشاء رموز
    db = SessionLocal()
    db.add(Passcode(code="teacher-code-1", is_master=False, used=False))
    db.commit()
    db.close()
    with TestClient(app) as teacher:
        teacher.post("/login", data={"code": "teacher-code-1"}, follow_redirects=False)
        r = teacher.post("/passcode/new", follow_redirects=False)
        assert r.headers["location"] == "/dashboard?err=notmaster"
        assert teacher.get("/passcodes", follow_redirects=False).headers["location"] == "/dashboard?err=notmaster"


def test_generate_guide_and_lesson_are_stored_in_their_folders(client):
    login_owner(client)
    spec, subj = "ميكانيك إصلاح المركبات الخفيفة", "ضبط المحرك"

    r = client.post("/generate", data={"kind": "guide", "specialization": spec, "subject_name": subj},
                    follow_redirects=False)
    assert r.status_code == 302
    assert "ok=generated" in r.headers["location"] and "type=guide" in r.headers["location"]

    r = client.post("/generate", data={"kind": "lesson", "specialization": spec, "subject_name": subj},
                    follow_redirects=False)
    assert r.status_code == 302
    assert "type=lesson" in r.headers["location"]

    db = SessionLocal()
    try:
        guide = db.query(Guide).order_by(Guide.id.desc()).first()
        lesson = db.query(Lesson).order_by(Lesson.id.desc()).first()
        assert guide is not None and lesson is not None
        assert guide.subject.name == subj and guide.subject.specialization.name == spec
        assert lesson.subject.name == subj and lesson.subject.specialization.name == spec
        assert len(guide.content) > 500
        assert guide.generator == "builtin"  # المولد المدمج (بدون إنترنت)
        assert lesson.generator == "builtin"

        # العرض للوحة والمحتوى
        dash = client.get("/dashboard")
        assert dash.status_code == 200
        assert guide.title in dash.text
        assert lesson.title in dash.text
        assert client.get(f"/view/guide/{guide.id}").status_code == 200
        assert client.get(f"/view/lesson/{lesson.id}").status_code == 200
    finally:
        db.close()


def test_same_subject_in_two_specializations_stays_separate(client):
    """المادة نفسها في تخصصين مختلفين = مادتان مستقلتان (لا تختلط الأدلة)"""
    login_owner(client)
    subj = "السلامة المهنية"
    specs = ["الإلكترونيك", "البناء والأشغال العمومية"]
    for spec in specs:
        r = client.post("/generate", data={"kind": "guide", "specialization": spec, "subject_name": subj},
                        follow_redirects=False)
        assert "ok=generated" in r.headers["location"]

    db = SessionLocal()
    try:
        subjects = db.query(Subject).filter(Subject.name == subj).all()
        by_spec = {s.specialization.name: s for s in subjects}
        assert set(by_spec) == set(specs)
        assert by_spec[specs[0]].id != by_spec[specs[1]].id
        for s in subjects:
            assert len(s.guides) == 1
            assert s.guides[0].subject_id == s.id
        # التخصصات مُنشأة مرّة واحدة فقط
        assert db.query(Specialization).filter(Specialization.name == specs[0]).count() == 1
    finally:
        db.close()


def test_edit_and_delete(client):
    login_owner(client)
    client.post("/generate", data={"kind": "lesson", "specialization": "الخياطة", "subject_name": "القص والخياطة"},
                follow_redirects=False)
    db = SessionLocal()
    lesson = db.query(Lesson).order_by(Lesson.id.desc()).first()
    lesson_id = lesson.id
    db.close()

    assert client.get(f"/edit/lesson/{lesson_id}").status_code == 200
    r = client.post(f"/edit/lesson/{lesson_id}", data={"title": "عنوان معدّل", "content": "<h3>محتوى جديد</h3>"},
                    follow_redirects=False)
    assert r.status_code == 302
    view = client.get(f"/view/lesson/{lesson_id}")
    assert "عنوان معدّل" in view.text and "محتوى جديد" in view.text

    assert client.get(f"/delete/lesson/{lesson_id}").status_code == 200
    client.post(f"/delete/lesson/{lesson_id}", follow_redirects=False)
    assert client.get(f"/view/lesson/{lesson_id}").status_code == 404


def test_missing_fields_redirect_with_error(client):
    login_owner(client)
    r = client.post("/generate", data={"kind": "guide", "specialization": " ", "subject_name": ""},
                    follow_redirects=False)
    assert r.headers["location"] == "/dashboard?err=missing"


def test_pwa_assets_are_served(client):
    m = client.get("/manifest.webmanifest")
    assert m.status_code == 200
    assert '"start_url"' in m.text and "icons" in m.text

    sw = client.get("/sw.js")
    assert sw.status_code == 200
    assert sw.headers.get("service-worker-allowed") == "/"
    assert "CACHE_VERSION" in sw.text

    off = client.get("/offline")
    assert off.status_code == 200 and "لا يوجد اتصال" in off.text

    for icon in ("/static/icons/icon-192.png", "/static/icons/icon-512.png",
                 "/static/icons/maskable-512.png", "/static/icons/apple-touch-icon.png",
                 "/static/favicon.ico"):
        assert client.get(icon).status_code == 200

    login_page = client.get("/login")
    assert 'rel="manifest"' in login_page.text
    assert "theme-color" in login_page.text


def test_api_status(client):
    r = client.get("/api/status")
    assert r.status_code == 200
    data = r.json()
    assert data["app"] == "dalili"
    assert data["database"]["connected"] is True
    assert data["database"]["backend"] == "sqlite"
    assert "ai" in data
