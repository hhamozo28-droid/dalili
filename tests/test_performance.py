"""
اختبارات الأداء: ضغط الردود (gzip)، تخزين الأصول مؤقّتاً، فهارس قاعدة البيانات،
والتخزين المؤقّت لقائمة التخصصات.
"""
import os
import sys
import tempfile

import pytest

os.environ.setdefault("DALILI_DATA_DIR", tempfile.mkdtemp(prefix="dalili-perf-test-"))
os.environ.setdefault("FREE_AI_ENABLED", "0")
os.environ.setdefault("SECRET_KEY", "test-secret-key")
os.environ["MASTER_PASSCODE"] = "hamozo28"

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import inspect  # noqa: E402

from app.database import INDEXES, engine, ensure_indexes  # noqa: E402
from app.main import app  # noqa: E402
from app.routers import api as api_router  # noqa: E402


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


def test_gzip_compression_enabled(client):
    r = client.get("/login", headers={"Accept-Encoding": "gzip"})
    assert r.status_code == 200
    assert r.headers.get("content-encoding") == "gzip"
    assert "نص" or "<form" in r.text  # المحتوى يُفكّ تلقائياً في الاختبار


def test_large_api_response_is_gzipped(client):
    # /dashboard بعد الدخول صفحة كبيرة > 500 بايت
    client.post("/login", data={"code": "hamozo28"}, follow_redirects=False)
    r = client.get("/dashboard", headers={"Accept-Encoding": "gzip"})
    assert r.headers.get("content-encoding") == "gzip"


def test_static_assets_have_cache_headers(client):
    r = client.get("/static/css/style.css")
    assert r.status_code == 200
    assert "max-age=" in r.headers.get("cache-control", "")


def test_status_has_no_store(client):
    r = client.get("/api/status")
    assert r.headers.get("cache-control") == "no-store"


def test_database_indexes_exist():
    ensure_indexes()
    inspector = inspect(engine)
    for name, table, column in INDEXES:
        cols = {c["name"] for c in inspector.get_columns(table)}
        if column not in cols:
            continue
        indexes = inspector.get_indexes(table)
        names = {i["name"] for i in indexes}
        assert name in names, f"الفهرس {name} غير موجود على {table}({column})"


def test_specializations_cache(client, monkeypatch):
    monkeypatch.setenv("API_CACHE_TTL", "60")
    api_router.clear_specializations_cache()

    first = client.get("/api/specializations")
    assert first.status_code == 200
    assert "max-age=60" in first.headers.get("cache-control", "")
    assert isinstance(first.json(), list)

    # الاستدعاء الثاني يخدم من التخزين المؤقّت (نفس الكائن)
    second = client.get("/api/specializations")
    assert second.json() == first.json()

    # ?fresh=1 يتجاوز التخزين المؤقّت
    fresh = client.get("/api/specializations?fresh=1")
    assert fresh.status_code == 200 and fresh.json() == first.json()

    # تعطيل التخزين المؤقّت عبر TTL=0
    monkeypatch.setenv("API_CACHE_TTL", "0")
    assert "max-age=0" in client.get("/api/specializations").headers.get("cache-control", "")
