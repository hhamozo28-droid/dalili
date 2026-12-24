"""
محدّد محاولات الدخول الفاشلة — حماية الرموز من التخمين (brute force).

نافذة زمنية منزلقة لكل عنوان IP: بعد عدد معيّن من المحاولات الفاشلة
يُحجَب العنوان مؤقّتاً. التخزين في الذاكرة (يكفي لـ Vercel Serverless
وللتشغيل المحلي؛ كل نسخة تحتفظ بعدّادها الخاص).

قابل للضبط عبر متغيّرات البيئة:
  LOGIN_MAX_ATTEMPTS    عدد المحاولات الفاشلة المسموح بها (افتراضي 10)
  LOGIN_WINDOW_SECONDS  طول نافذة العدّ بالثواني (افتراضي 300)
  LOGIN_BLOCK_SECONDS   مدة الحجب بعد تجاوز الحدّ (افتراضي 300)
  LOGIN_THROTTLE=0      تعطيل الحماية (للاختبارات فقط)
"""
import os
import threading
import time
from collections import defaultdict, deque

from fastapi import Request

_LOCK = threading.Lock()
_FAILURES: dict[str, deque] = defaultdict(deque)


def _int_env(name: str, default: int, minimum: int = 1) -> int:
    try:
        return max(minimum, int(os.environ.get(name) or default))
    except ValueError:
        return default


def enabled() -> bool:
    return (os.environ.get("LOGIN_THROTTLE") or "1").strip().lower() not in ("0", "false", "no", "off")


def max_attempts() -> int:
    return _int_env("LOGIN_MAX_ATTEMPTS", 10)


def window_seconds() -> int:
    return _int_env("LOGIN_WINDOW_SECONDS", 300, minimum=5)


def block_seconds() -> int:
    return _int_env("LOGIN_BLOCK_SECONDS", 300, minimum=5)


def client_key(request: Request) -> str:
    """مفتاح العميل: أول عنوان في X-Forwarded-For (Vercel) ثم عنوان الاتصال"""
    forwarded = (request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
    if forwarded:
        return forwarded
    real_ip = (request.headers.get("x-real-ip") or "").strip()
    if real_ip:
        return real_ip
    return request.client.host if request.client else "unknown"


def _prune(bucket: deque, now: float, window: int) -> None:
    cutoff = now - window
    while bucket and bucket[0] < cutoff:
        bucket.popleft()


def blocked_for(key: str) -> int:
    """عدد الثواني المتبقية للحجب (0 = غير محجوب)"""
    if not enabled():
        return 0
    now = time.time()
    window = window_seconds()
    with _LOCK:
        bucket = _FAILURES.get(key)
        if not bucket:
            return 0
        _prune(bucket, now, window)
        if len(bucket) < max_attempts():
            return 0
        elapsed = now - bucket[-1]
        remaining = int(block_seconds() - elapsed)
        return remaining if remaining > 0 else 0


def record_failure(key: str) -> int:
    """تسجيل محاولة فاشلة — يُرجع عدد المحاولات المتبقية قبل الحجب"""
    if not enabled():
        return max_attempts()
    now = time.time()
    with _LOCK:
        # تنظيف دوري بسيط لتفادي تضخّم الذاكرة
        if len(_FAILURES) > 5000:
            for k in list(_FAILURES)[:1000]:
                if not _FAILURES[k] or _FAILURES[k][-1] < now - window_seconds():
                    _FAILURES.pop(k, None)
        bucket = _FAILURES[key]
        _prune(bucket, now, window_seconds())
        bucket.append(now)
        return max(0, max_attempts() - len(bucket))


def reset(key: str) -> None:
    """تصفير العدّاد بعد نجاح الدخول"""
    with _LOCK:
        _FAILURES.pop(key, None)


def clear_all() -> None:
    """للاختبارات: تفريغ كل العدّادات"""
    with _LOCK:
        _FAILURES.clear()
