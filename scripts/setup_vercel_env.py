#!/usr/bin/env python3
"""
ضبط متغيّرات البيئة على Vercel لتطبيق dalili (Neon + الرمز الرئيسي + الأسرار).

يقرأ القيم من البيئة أو من ملف `.env` المحلي (لا يخزّن أي سرّ داخل الكود):

    DATABASE_URL        رابط Neon (يُفضّل Pooled — يحتوي -pooler)
    SECRET_KEY          مفتاح توقيع الجلسات (يُولَّد تلقائياً إن غاب)
    MASTER_PASSCODE     الرمز الرئيسي الدائم (مثال: hamozo28)
    OWNER_PASSCODE      من يستطيع إنشاء رموز جديدة (افتراضياً: نفس الرمز الرئيسي)
    GEMINI_API_KEY      اختياري

الاستعمال:

    export VERCEL_TOKEN=...            # من https://vercel.com/account/tokens
    python scripts/setup_vercel_env.py --dry-run   # عرض ما سيُرسل فقط
    python scripts/setup_vercel_env.py             # ضبط المتغيّرات فعلياً
    python scripts/setup_vercel_env.py --link-git  # + ربط المشروع بمستودع GitHub

المتغيّرات المطلوبة تُضبط على النطاقات الثلاثة: production / preview / development.
"""
from __future__ import annotations

import argparse
import json
import os
import secrets
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

API = "https://api.vercel.com"
PROJECT_NAME = "dalili"
REPO = "hhamozo28-droid/dalili"
TARGETS = ["production", "preview", "development"]

# المتغيّرات التي تُقرأ من البيئة/`.env` وتُرسل إلى Vercel
ENV_KEYS = [
    "DATABASE_URL",
    "SECRET_KEY",
    "MASTER_PASSCODE",
    "INITIAL_PASSCODE",
    "OWNER_PASSCODE",
    "GEMINI_API_KEY",
]
REQUIRED = ["DATABASE_URL", "MASTER_PASSCODE"]


def _load_env() -> None:
    """تحميل .env المحلي دون استبدال ما هو مضبوط في البيئة"""
    try:
        from dotenv import load_dotenv
        load_dotenv(os.path.join(ROOT, ".env"))
    except Exception:
        pass


def _request(method: str, path: str, token: str, body: dict | None = None,
             retries: int = 4, timeout: int = 20) -> tuple[int, dict | str]:
    """طلب إلى Vercel API مع إعادة المحاولة عند انقطاع الشبكة"""
    url = path if path.startswith("http") else API + path
    data = json.dumps(body).encode() if body is not None else None
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "User-Agent": "dalili-setup/1.0",
    }
    last: tuple[int, str] = (0, "")
    for attempt in range(retries):
        try:
            req = Request(url, data=data, headers=headers, method=method)
            with urlopen(req, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8", "replace")
                try:
                    return resp.status, json.loads(raw)
                except json.JSONDecodeError:
                    return resp.status, raw
        except HTTPError as e:
            raw = e.read().decode("utf-8", "replace")
            try:
                return e.code, json.loads(raw)
            except json.JSONDecodeError:
                return e.code, raw
        except (URLError, TimeoutError, OSError) as e:  # شبكة متقطّعة
            last = (0, f"{type(e).__name__}: {e}")
            time.sleep(1.5 * (attempt + 1))
    return last


def _err_text(payload: object) -> str:
    if isinstance(payload, dict):
        err = payload.get("error") or payload
        if isinstance(err, dict):
            return f"{err.get('code', '')}: {err.get('message', '')}".strip(": ")
        return str(err)
    return str(payload)[:300]


def check_token(token: str) -> bool:
    code, payload = _request("GET", "/v2/user", token)
    if code == 200 and isinstance(payload, dict):
        user = payload.get("user", payload)
        print(f"✅ التوكن صالح — الحساب: {user.get('username') or user.get('email') or user.get('id')}")
        return True
    if code in (401, 403):
        print(f"❌ التوكن مرفوض من Vercel (HTTP {code}): {_err_text(payload)}")
        print("   أنشئ توكناً جديداً من https://vercel.com/account/tokens ثم أعد المحاولة.")
    else:
        print(f"❌ تعذّر التحقّق من التوكن (HTTP {code}): {_err_text(payload)}")
        print("   (غالباً مشكلة شبكة مؤقّتة — أعد المحاولة)")
    return False


def get_or_create_project(token: str, link_git: bool) -> dict | None:
    code, payload = _request("GET", f"/v9/projects/{PROJECT_NAME}", token)
    if code == 200 and isinstance(payload, dict):
        print(f"✅ المشروع موجود: {payload.get('name')} ({payload.get('id')})")
        return payload
    if code not in (400, 404):
        print(f"⚠️ استعلام المشروع: HTTP {code} — {_err_text(payload)}")
    body: dict = {"name": PROJECT_NAME}
    if link_git:
        body["gitRepository"] = {"type": "github", "repo": REPO}
    code, payload = _request("POST", "/v11/projects", token, body)
    if code in (200, 201) and isinstance(payload, dict):
        print(f"✅ تم إنشاء المشروع: {payload.get('name')} ({payload.get('id')})")
        return payload
    print(f"❌ فشل إنشاء المشروع (HTTP {code}): {_err_text(payload)}")
    return None


def set_env(token: str, project: dict, values: dict, dry_run: bool) -> int:
    pid = project.get("id") or PROJECT_NAME
    existing = {}
    code, payload = _request("GET", f"/v9/projects/{pid}/env?decrypt=true", token)
    if code == 200 and isinstance(payload, dict):
        for item in payload.get("envs", []):
            existing.setdefault(item.get("key"), item.get("id"))
    failures = 0
    for key, value in values.items():
        if dry_run:
            shown = value if key in ("MASTER_PASSCODE", "OWNER_PASSCODE") else "***"
            print(f"   [dry-run] {key}={shown} → {','.join(TARGETS)}")
            continue
        if key in existing:  # تحديث قيمة قائمة — لا نرسل type (Vercel يرفض تغيير نوع متغيّر Sensitive)
            code, payload = _request(
                "PATCH", f"/v9/projects/{pid}/env/{existing[key]}", token,
                {"value": value, "target": TARGETS},
            )
        else:
            code, payload = _request(
                "POST", f"/v10/projects/{pid}/env?upsert=true", token,
                {"key": key, "value": value, "type": "encrypted", "target": TARGETS},
            )
        if code in (200, 201):
            print(f"✅ {key} مضبوط على Vercel ({','.join(TARGETS)})")
        else:
            failures += 1
            print(f"❌ {key}: HTTP {code} — {_err_text(payload)}")
    return failures


def main() -> int:
    parser = argparse.ArgumentParser(description="ضبط متغيّرات البيئة على Vercel")
    parser.add_argument("--token", default=os.environ.get("VERCEL_TOKEN", ""),
                        help="توكن Vercel (أو VERCEL_TOKEN في البيئة)")
    parser.add_argument("--dry-run", action="store_true", help="عرض فقط بدون تعديل")
    parser.add_argument("--link-git", action="store_true",
                        help="ربط المشروع بمستودع GitHub عند إنشائه")
    args = parser.parse_args()

    _load_env()
    token = (args.token or os.environ.get("VERCEL_TOKEN") or "").strip()
    if not token:
        print("❌ VERCEL_TOKEN غير مضبوط — أنشئ توكناً من https://vercel.com/account/tokens")
        return 2

    values: dict[str, str] = {}
    for key in ENV_KEYS:
        val = (os.environ.get(key) or "").strip()
        if val:
            values[key] = val
    missing = [k for k in REQUIRED if not values.get(k)]
    if missing:
        print(f"❌ متغيّرات ناقصة: {', '.join(missing)} — اضبطها في .env أو في البيئة")
        return 2
    if "SECRET_KEY" not in values:
        values["SECRET_KEY"] = secrets.token_urlsafe(32)
        print("ℹ️ تم توليد SECRET_KEY جديد (احفظه في .env لاستعماله محلياً أيضاً)")
    if "OWNER_PASSCODE" not in values:
        values["OWNER_PASSCODE"] = values["MASTER_PASSCODE"]

    if not check_token(token):
        return 1

    project = get_or_create_project(token, args.link_git)
    if not project:
        return 1

    failures = set_env(token, project, values, args.dry_run)
    if failures:
        print(f"⚠️ فشل ضبط {failures} متغيّراً — أعد تشغيل السكربت")
        return 1
    print("\n✅ تم. الخطوات التالية:")
    print("   1) انشر:  vercel deploy --prod --token=$VERCEL_TOKEN   (أو ادفع إلى main مع VERCEL_TOKEN في أسرار GitHub)")
    print("   2) تحقّق: python scripts/check_live.py https://<project>.vercel.app")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
