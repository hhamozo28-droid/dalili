"""
وسيط إعادة كتابة المسار (rewrite-prefix middleware)

على Vercel، يُوجَّه كل طلب إلى الدالة `/api/index` (حسب vercel.json)، فتصل
إلى تطبيق FastAPI بالمسار «/api/index» بدلاً من المسار الأصلي (/login …).
هذا الوسيط يُزيل تلك البادئة قبل التوجيه الداخلي، فيعمل التطبيق نفسه محلياً
وعلى Vercel بلا أي فرق.

ملاحظة: نضعه وسيطاً داخل التطبيق (وليس غلافاً خارجياً في api/index.py) لأن
Vercel يحلّل `app = FastAPI()` تحليلاً ساكناً ليعرف نقطة الدخول.
"""
REWRITE_PREFIX = "/api/index"


class RewritePrefixMiddleware:
    """ASGI middleware يُزيل بادئة /api/index من مسار الطلب"""

    def __init__(self, app, prefix: str = REWRITE_PREFIX):
        self.app = app
        self.prefix = prefix.rstrip("/")

    async def __call__(self, scope, receive, send):
        if scope.get("type") in ("http", "websocket"):
            path = scope.get("path", "") or ""
            if path == self.prefix or path.startswith(self.prefix + "/"):
                new_path = path[len(self.prefix):] or "/"
                scope = dict(scope)
                scope["path"] = new_path
                raw_path = scope.get("raw_path")
                if raw_path:
                    query = raw_path.split(b"?", 1)[1] if b"?" in raw_path else b""
                    scope["raw_path"] = new_path.encode("utf-8") + (b"?" + query if query else b"")
        await self.app(scope, receive, send)
