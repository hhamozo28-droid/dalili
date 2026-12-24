"""
اختبارات مدخل Vercel Serverless (api/index.py)

Vercel يوجّه كل الطلبات إلى /api/index، فيجب أن يستلم FastAPI المسار الأصلي
(/login، /api/status، ...) لا /api/index. هذا ما يتحقق منه الغلاف.
"""
import os
import sys
import tempfile

os.environ.setdefault("DALILI_DATA_DIR", tempfile.mkdtemp(prefix="dalili-vercel-test-"))
os.environ.setdefault("FREE_AI_ENABLED", "0")
os.environ.setdefault("SECRET_KEY", "test-secret-key")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from fastapi.testclient import TestClient  # noqa: E402

from api.index import app as vercel_app  # noqa: E402


def test_login_is_served_through_rewrite_prefix():
    with TestClient(vercel_app) as c:
        r = c.get("/api/index/login")
        assert r.status_code == 200
        assert "رمز الدخول" in r.text or "<form" in r.text


def test_root_redirects_through_rewrite_prefix():
    with TestClient(vercel_app) as c:
        r = c.get("/api/index/", follow_redirects=False)
        assert r.status_code == 302 and r.headers["location"] == "/login"


def test_api_status_through_rewrite_prefix():
    with TestClient(vercel_app) as c:
        r = c.get("/api/index/api/status")
        assert r.status_code == 200 and r.json()["app"] == "dalili"


def test_original_paths_still_work_without_prefix():
    with TestClient(vercel_app) as c:
        assert c.get("/api/status").status_code == 200
        assert c.get("/login").status_code == 200


def test_login_flow_through_rewrite_prefix():
    with TestClient(vercel_app) as c:
        r = c.post("/api/index/login", data={"code": "hamozo28"}, follow_redirects=False)
        assert r.status_code == 302 and r.headers["location"] == "/dashboard"
        d = c.get("/api/index/dashboard")
        assert d.status_code == 200 and "لوحة الأساتذة" in d.text
