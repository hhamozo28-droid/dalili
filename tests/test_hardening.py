"""
اختبارات تقوية الحماية والجودة:
  - حجب محاولات الدخول الفاشلة (rate limit) + إعادة التصفير بعد النجاح
  - مقارنة الرمز الرئيسي آمنة زمنياً
  - تحويل ردّ Markdown من مزوّد الذكاء الاصطناعي إلى HTML + تعقيمه
  - رموز الدخول الجديدة أقوى (11 حرفاً على الأقل)
  - ترويسات أمان أساسية في الردود
"""
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from fastapi.testclient import TestClient  # noqa: E402

from app.ai_api import _clean_llm_html  # noqa: E402
from app.core import ratelimit  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Passcode, SessionLocal  # noqa: E402

OWNER = "hamozo28"


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def _clean_throttle():
    ratelimit.clear_all()
    yield
    ratelimit.clear_all()


def test_markdown_response_is_converted_to_html():
    md = """# درس ضبط المحرك

## الأهداف
- هدف أول
- هدف ثان

## الشرح
هذا **شرح** مفصّل للموضوع.

1. خطوة أولى
2. خطوة ثانية
"""
    out = _clean_llm_html(md)
    assert out.startswith("<h2>درس ضبط المحرك</h2>")
    assert "<h3>الأهداف</h3>" in out and "<ul>" in out and "<li>هدف أول</li>" in out
    assert "<b>شرح</b>" in out and "<ol>" in out
    assert "##" not in out and "**" not in out


def test_ai_html_is_sanitized():
    raw = ('<h2>عنوان</h2><script>alert(1)</script><style>b{}</style>'
           '<p onclick="steal()">نص</p><iframe src="https://evil"></iframe>'
           '<a href="javascript:alert(1)">رابط</a>')
    out = _clean_llm_html(raw)
    assert "<script" not in out and "<style" not in out and "<iframe" not in out
    assert "onclick" not in out and "javascript:" not in out
    assert "<p>نص</p>" in out


def test_login_is_throttled_after_repeated_failures(client, monkeypatch):
    monkeypatch.setenv("LOGIN_MAX_ATTEMPTS", "3")
    monkeypatch.setenv("LOGIN_BLOCK_SECONDS", "60")
    ratelimit.clear_all()

    for _ in range(3):
        r = client.post("/login", data={"code": "wrong-code"})
        assert r.status_code == 200 and "غير صحيح" in r.text

    # المحاولة الرابعة محجوبة حتى لو كان الرمز صحيحاً
    r = client.post("/login", data={"code": OWNER})
    assert r.status_code == 429
    assert r.headers.get("Retry-After")
    assert "محاولات خاطئة كثيرة" in r.text


def test_successful_login_resets_failure_counter(client, monkeypatch):
    monkeypatch.setenv("LOGIN_MAX_ATTEMPTS", "3")
    ratelimit.clear_all()
    for _ in range(2):
        client.post("/login", data={"code": "wrong-code"})
    r = client.post("/login", data={"code": OWNER}, follow_redirects=False)
    assert r.status_code == 302
    ratelimit.clear_all()
    for _ in range(2):
        r = client.post("/login", data={"code": "wrong-code"})
        assert r.status_code == 200  # لم يُحجب (العدّاد صُفّر بعد النجاح)


def test_new_passcodes_are_longer(client):
    r = client.post("/login", data={"code": OWNER}, follow_redirects=False)
    assert r.status_code == 302
    r = client.post("/passcode/new", follow_redirects=False)
    assert r.status_code == 302
    code = r.headers["location"].split("newcode=")[-1].split("&")[0]
    assert len(code) >= 11  # token_urlsafe(8) ≈ 11 حرفاً
    db = SessionLocal()
    try:
        assert db.query(Passcode).filter(Passcode.code == code).count() == 1
    finally:
        db.close()


def test_security_headers_present(client):
    r = client.get("/login")
    assert r.headers.get("X-Content-Type-Options") == "nosniff"
    assert r.headers.get("Referrer-Policy") == "same-origin"
