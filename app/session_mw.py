"""
AdaptiveSessionMiddleware — نفس SessionMiddleware في Starlette لكن مع

ضبط تلقائي لخصائص الكوكي حسب البروتوكول:
  - HTTPS (Vercel / معاينة e2b داخل iframe): SameSite=None + Secure
    حتى يُرسَل الكوكي داخل الإطار الخارجي ولا يرجع المستخدم إلى صفحة الدخول.
  - HTTP (تطوير محلي على localhost): SameSite=Lax بدون Secure
    (لأن المتصفح يرفض SameSite=None بدون Secure على HTTP).

الكشف يتم لكل طلب عبر scheme أو ترويسة X-Forwarded-Proto.
"""
import json
from base64 import b64decode, b64encode
from typing import Literal

from itsdangerous import BadSignature, TimestampSigner
from starlette.datastructures import MutableHeaders
from starlette.middleware.sessions import SessionMiddleware
from starlette.requests import HTTPConnection
from starlette.types import ASGIApp, Message, Receive, Scope, Send


def _is_https(scope: Scope) -> bool:
    if scope.get("scheme") == "https":
        return True
    for k, v in scope.get("headers") or []:
        if k.lower() == b"x-forwarded-proto" and v.decode("latin-1").split(",")[0].strip() == "https":
            return True
    return False


class AdaptiveSessionMiddleware(SessionMiddleware):
    def __init__(
        self,
        app: ASGIApp,
        secret_key: str,
        session_cookie: str = "session",
        max_age: int | None = 14 * 24 * 60 * 60,
        path: str = "/",
        same_site: Literal["lax", "strict", "none"] = "lax",
        https_only: bool = False,
        domain: str | None = None,
    ) -> None:
        super().__init__(
            app,
            secret_key=secret_key,
            session_cookie=session_cookie,
            max_age=max_age,
            path=path,
            same_site=same_site,
            https_only=https_only,
            domain=domain,
        )
        self._domain = domain

    def _flags(self, scope: Scope) -> str:
        if _is_https(scope):
            # مطلوب للمعاينة داخل iframe (e2b) ولـ Vercel
            flags = "httponly; samesite=none; secure"
        else:
            flags = "httponly; samesite=lax"
        if self._domain is not None:
            flags += f"; domain={self._domain}"
        return flags

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in ("http", "websocket"):  # pragma: no cover
            await self.app(scope, receive, send)
            return

        connection = HTTPConnection(scope)
        initial_session_was_empty = True

        if self.session_cookie in connection.cookies:
            data = connection.cookies[self.session_cookie].encode("utf-8")
            try:
                data = self.signer.unsign(data, max_age=self.max_age)
                scope["session"] = json.loads(b64decode(data))
                initial_session_was_empty = False
            except BadSignature:
                scope["session"] = {}
        else:
            scope["session"] = {}

        security_flags = self._flags(scope)

        async def send_wrapper(message: Message) -> None:
            if message["type"] == "http.response.start":
                if scope["session"]:
                    data = b64encode(json.dumps(scope["session"]).encode("utf-8"))
                    data = self.signer.sign(data)
                    headers = MutableHeaders(scope=message)
                    header_value = "{session_cookie}={data}; path={path}; {max_age}{security_flags}".format(
                        session_cookie=self.session_cookie,
                        data=data.decode("utf-8"),
                        path=self.path,
                        max_age=f"Max-Age={self.max_age}; " if self.max_age else "",
                        security_flags=security_flags,
                    )
                    headers.append("Set-Cookie", header_value)
                elif not initial_session_was_empty:
                    headers = MutableHeaders(scope=message)
                    headers.append(
                        "Set-Cookie",
                        f"{self.session_cookie}=null; path={self.path}; expires=Thu, 01 Jan 1970 00:00:00 GMT; "
                        f"{security_flags}",
                    )
                    scope["session"].clear()
            await send(message)

        await self.app(scope, receive, send_wrapper)
