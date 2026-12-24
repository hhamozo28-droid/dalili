"""
مدخل Vercel Serverless — يغلّف تطبيق FastAPI

الرابط: https://<project>.vercel.app/...  ->  /api/index

مهم: vercel.json يوجّه كل الطلبات إلى /api/index، فتصل إلى تطبيق FastAPI
بالمسار «/api/index» بدلاً من المسار الأصلي (مثل /login). لذلك نلفّ التطبيق
بغلاف ASGI صغير يُعيد المسار الأصلي قبل أن يستلمه FastAPI.
"""
import os
import sys

# إضافة جذر المشروع إلى مسار الاستيراد حتى نتمكن من استيراد حزمة app
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from app.main import app as fastapi_app  # noqa: E402

# البادئة التي يضيفها rewrite في Vercel
_REWRITE_PREFIX = "/api/index"


class VercelRewriteAdapter:
    """يُزيل بادئة /api/index التي يضيفها Vercel rewrite قبل تمرير الطلب لـ FastAPI"""

    def __init__(self, asgi_app):
        self.asgi_app = asgi_app

    async def __call__(self, scope, receive, send):
        if scope.get("type") == "http":
            path = scope.get("path", "") or ""
            # تشخيص مؤقت: /__debug يعرض ما يستلمه التطبيق من Vercel
            if path.rstrip("/").endswith("__debug"):
                import json as _json
                body = _json.dumps({
                    "path": path,
                    "raw_path": str(scope.get("raw_path")),
                    "root_path": scope.get("root_path"),
                    "headers": {k.decode(): v.decode() for k, v in scope.get("headers", [])},
                }).encode()
                await send({"type": "http.response.start", "status": 200,
                            "headers": [(b"content-type", b"application/json")]})
                await send({"type": "http.response.body", "body": body})
                return
            if path == _REWRITE_PREFIX or path.startswith(_REWRITE_PREFIX + "/"):
                new_path = path[len(_REWRITE_PREFIX):] or "/"
                scope = dict(scope)
                scope["path"] = new_path
                if scope.get("raw_path"):
                    scope["raw_path"] = new_path.encode("utf-8")
        await self.asgi_app(scope, receive, send)


# Vercel يبحث عن المتغير app
app = VercelRewriteAdapter(fastapi_app)
