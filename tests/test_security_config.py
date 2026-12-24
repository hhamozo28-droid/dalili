"""
اختبارات الأمان والإعدادات

الهدف: التأكّد من عدم وجود أي رمز/مفتاح مضمّن في الكود، وأن كل الرموز
والمفاتيح تُقرأ من متغيّرات البيئة فقط.
"""
import os
import re
from pathlib import Path

import pytest

from app.core import config

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def test_master_codes_only_from_env(monkeypatch):
    monkeypatch.delenv("MASTER_PASSCODE", raising=False)
    monkeypatch.delenv("INITIAL_PASSCODE", raising=False)
    assert config.master_codes() == set()  # لا رمز مضمّن افتراضي

    monkeypatch.setenv("MASTER_PASSCODE", "alpha, beta ,")
    monkeypatch.setenv("INITIAL_PASSCODE", "gamma")
    assert config.master_codes() == {"alpha", "beta", "gamma"}


def test_owner_codes_default_to_master(monkeypatch):
    monkeypatch.delenv("OWNER_PASSCODE", raising=False)
    monkeypatch.setenv("MASTER_PASSCODE", "alpha")
    assert config.owner_codes() == {"alpha"}

    monkeypatch.setenv("OWNER_PASSCODE", "boss1, boss2")
    assert config.owner_codes() == {"boss1", "boss2"}


def test_secret_key_from_env_or_random(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "explicit-secret")
    assert config.secret_key() == "explicit-secret"

    monkeypatch.delenv("SECRET_KEY", raising=False)
    monkeypatch.setattr(config, "_ephemeral_secret", None)
    first = config.secret_key()
    assert len(first) >= 32
    assert first == config.secret_key()  # ثابت داخل نفس العملية
    assert first not in {"dalili-default-secret", "dalili-secret-change-in-production"}


def test_no_hardcoded_passcodes_or_secrets_in_source():
    """حارس انحدار: لا رموز/مفاتيح مكتوبة داخل كود التطبيق"""
    patterns = [
        re.compile(r"hamozo28"),
        re.compile(r"vcp_[A-Za-z0-9]{20,}"),
        re.compile(r"ghp_[A-Za-z0-9]{20,}"),
        re.compile(r"AIza[0-9A-Za-z_\-]{30,}"),
        re.compile(r"dalili-default-secret"),
    ]
    offenders = []
    for path in (PROJECT_ROOT / "app").rglob("*"):
        if path.suffix not in {".py", ".html", ".js", ".css", ".webmanifest", ".json"}:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for pattern in patterns:
            if pattern.search(text):
                offenders.append(f"{path.relative_to(PROJECT_ROOT)}: {pattern.pattern}")
    assert offenders == []


def test_env_example_has_no_real_secrets():
    text = (PROJECT_ROOT / ".env.example").read_text(encoding="utf-8")
    assert not re.search(r"ghp_[A-Za-z0-9]{20,}", text)
    assert not re.search(r"vcp_[A-Za-z0-9]{20,}", text)
    assert not re.search(r"AIza[0-9A-Za-z_\-]{30,}", text)


@pytest.fixture()
def _client_with_env(monkeypatch):
    monkeypatch.setenv("FREE_AI_ENABLED", "0")
    monkeypatch.setenv("SECRET_KEY", "test-secret-key")
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as client:
        yield client


def test_master_login_rejected_when_env_not_set(_client_with_env, monkeypatch):
    monkeypatch.delenv("MASTER_PASSCODE", raising=False)
    monkeypatch.delenv("INITIAL_PASSCODE", raising=False)
    r = _client_with_env.post("/login", data={"code": "hamozo28"}, follow_redirects=False)
    assert r.status_code == 200  # صفحة خطأ الدخول، لا تحويل للوحة
    assert "غير صحيح" in r.text


def test_master_login_works_with_env_code(_client_with_env, monkeypatch):
    monkeypatch.setenv("MASTER_PASSCODE", "env-code-123")
    r = _client_with_env.post("/login", data={"code": "env-code-123"}, follow_redirects=False)
    assert r.status_code == 302 and r.headers["location"] == "/dashboard"
    # صاحب الرمز الرئيسي يستطيع الوصول إلى صفحة الرموز
    assert _client_with_env.get("/passcodes").status_code == 200


def test_non_owner_master_cannot_create_passcodes(_client_with_env, monkeypatch):
    monkeypatch.setenv("MASTER_PASSCODE", "teacher-master")
    monkeypatch.setenv("OWNER_PASSCODE", "boss-only")
    r = _client_with_env.post("/login", data={"code": "teacher-master"}, follow_redirects=False)
    assert r.status_code == 302
    r = _client_with_env.post("/passcode/new", follow_redirects=False)
    assert r.headers["location"] == "/dashboard?err=notmaster"
    assert os.environ["OWNER_PASSCODE"] == "boss-only"
