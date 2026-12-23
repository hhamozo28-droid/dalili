"""
أدوات ذكاء اصطناعي مجانية عبر رابط — بدون أي مفتاح API
=====================================================
سلسلة مزوّدين مجانيين (OpenAI-compatible) تُجرَّب بالترتيب:

  1) Pollinations Text API : POST https://text.pollinations.ai/openai
     (بدون مفتاح — حدّ: ردّ واحد كل 45 ثانية لكل شبكة)
  2) LLM7                  : POST https://api.llm7.io/v1/chat/completions
     (بدون مفتاح: Authorization: Bearer unused — حدّ حصّة مجانية)

قابل للضبط عبر متغيّرات البيئة:
  FREE_AI_ENABLED=0            تعطيل كل الأدوات المجانية
  FREE_AI_URL / FREE_AI_MODEL  استخدام رابط/نموذج واحد فقط (يتجاوز القائمة)
  FREE_AI_TIMEOUT              مهلة كل محاولة بالثواني (افتراضي 45)

كل الدوال ترجع/ترفع أخطاء واضحة تُعرض في /api/status، وعند فشل الجميع
يستخدم التطبيق المولد المدمج تلقائياً.
"""
import json
import os
import re
import time

import requests

_last_error = ""

# GitHub Models — مجاني بحساب GitHub (بدون مفتاح AI؛ نستعمل GITHUB_TOKEN إن وُجد)
GITHUB_MODELS = {
    "name": "github",
    "url": "https://models.github.ai/inference/chat/completions",
    "models": ["openai/gpt-4o-mini", "openai/gpt-4.1-mini", "meta/Llama-4-Scout-17B-16E-Instruct"],
    "headers": {"Accept": "application/json"},
    "extra_params": True,
    "needs_github_token": True,
}

# سلسلة المزوّدين المجانيين (بدون مفاتيح)
DEFAULT_PROVIDERS = [
    {
        "name": "pollinations",
        "url": "https://text.pollinations.ai/openai",
        "models": ["openai", "openai-fast", "gpt-oss"],
        "headers": {},
        "extra_params": False,     # يرفض temperature/max_tokens مع الأسماء المجانية
    },
    {
        "name": "llm7",
        "url": "https://api.llm7.io/v1/chat/completions",
        "models": ["gpt-oss:20b", "gpt-oss:120b", "Qwen3.8-Flash"],
        "headers": {"Authorization": "Bearer unused"},
        "extra_params": True,
    },
]


def enabled() -> bool:
    v = (os.environ.get("FREE_AI_ENABLED") or "1").strip().lower()
    return v not in ("0", "false", "no", "off")


def _timeout() -> int:
    try:
        return max(10, int(os.environ.get("FREE_AI_TIMEOUT") or 45))
    except ValueError:
        return 45


def github_token() -> str:
    return (os.environ.get("GITHUB_TOKEN") or os.environ.get("GITHUB_MODELS_TOKEN") or "").strip()


def providers() -> list:
    """قائمة المزوّدين المستعملة (رابط واحد مخصّص إن وُضع FREE_AI_URL)"""
    custom_url = (os.environ.get("FREE_AI_URL") or "").strip()
    if custom_url:
        return [{
            "name": "custom",
            "url": custom_url,
            "models": [os.environ.get("FREE_AI_MODEL") or "openai"],
            "headers": {},
            "extra_params": (os.environ.get("FREE_AI_EXTRA_PARAMS") or "") == "1",
        }]
    out = []
    # GitHub Models أولاً إن وُجد توكن GitHub (أكثر استقراراً ومجاني)
    if github_token():
        gh = dict(GITHUB_MODELS)
        gh["headers"] = {**gh["headers"], "Authorization": f"Bearer {github_token()}"}
        model_env = (os.environ.get("GITHUB_MODELS_MODEL") or "").strip()
        if model_env:
            gh["models"] = [model_env] + [m for m in gh["models"] if m != model_env]
        out.append(gh)
    out.extend(DEFAULT_PROVIDERS)
    return out


def last_error() -> str:
    return _last_error or ""


def status() -> dict:
    ps = providers()
    return {
        "enabled": enabled(),
        "github_token": bool(github_token()),
        "providers": [{"name": p["name"], "url": p["url"], "models": p["models"]} for p in ps],
        "url": ps[0]["url"] if ps else "",
        "model": ps[0]["models"][0] if ps else "",
        "timeout": _timeout(),
        "last_error": last_error(),
    }


def _parse_wait(body: str) -> int:
    """استخراج مدة الانتظار من رسالة الحدّ: Retry after 18s / retry_after: 29"""
    m = re.search(r"retry[_ ]after[^0-9]{0,5}(\d+)", body or "", re.IGNORECASE)
    if m:
        return min(int(m.group(1)) + 1, 65)
    return 0


def _extract_content(data) -> str:
    if isinstance(data, dict):
        if data.get("choices"):
            msg = data["choices"][0].get("message") or {}
            return (msg.get("content") or "").strip()
        if data.get("content"):
            return str(data["content"]).strip()
    return ""


def call(prompt: str, temperature: float = 0.7, max_tokens: int = 4000,
         timeout: int | None = None, retries: int = 1) -> str:
    """
    نداء أول مزوّد مجاني ينجح.
    retries: عدد الدورات على سلسلة المزوّدين (1 = محاولة واحدة لكل مزوّد).
    """
    global _last_error
    if not enabled():
        _last_error = "الأدوات المجانية معطّلة (FREE_AI_ENABLED=0)"
        raise RuntimeError(_last_error)

    tmo = timeout or _timeout()
    errors = []

    for _round in range(max(1, retries)):
        for prov in providers():
            for model in prov["models"]:
                payload = {
                    "model": model,
                    "messages": [{"role": "user", "content": prompt}],
                }
                if prov.get("extra_params"):
                    payload["temperature"] = temperature
                    payload["max_tokens"] = max_tokens
                try:
                    r = requests.post(prov["url"], json=payload, timeout=tmo,
                                      headers={"Content-Type": "application/json", **prov.get("headers", {})})
                    if r.status_code == 200:
                        content = _extract_content(r.json())
                        if content:
                            _last_error = ""
                            return content
                        errors.append(f"{prov['name']}/{model}: رد فارغ")
                        continue

                    body = r.text[:300]
                    errors.append(f"{prov['name']}/{model}: HTTP {r.status_code} {body[:120]}")

                    if r.status_code in (402, 429, 503, 504):
                        wait = _parse_wait(body)
                        # لا ننتظر طويلاً حتى لا نتجاوز مهلة الخادم (Vercel 60 ث)
                        if wait and wait <= 20 and _round < retries - 1:
                            time.sleep(wait)
                    continue
                except requests.RequestException as e:
                    errors.append(f"{prov['name']}/{model}: {type(e).__name__}")
                    continue

    _last_error = " | ".join(errors[:4]) if errors else "لا يوجد مزوّد مجاني متاح"
    raise RuntimeError(_last_error)


def check() -> dict:
    """فحص حقيقي سريع للأدوات المجانية"""
    if not enabled():
        return {"ok": False, "error": "FREE_AI_ENABLED=0"}
    try:
        reply = call("قل: تم", timeout=25, retries=1)
        return {"ok": True, "reply": reply[:50], "providers": [p["name"] for p in providers()]}
    except Exception as e:
        return {"ok": False, "error": str(e)[:400], "providers": [p["name"] for p in providers()]}
