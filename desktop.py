#!/usr/bin/env python3
"""
dalili — تشغيل التطبيق كبرنامج حاسوب مكتبي (نافذة أصلية بدون متصفح)

يُشغّل خادم FastAPI محلياً على 127.0.0.1 (منفذ حرّ)، ثم يفتح نافذة أصلية
بواسطة pywebview (WebView النظام). إذا لم تكن pywebview مثبّتة، يفتح
المتصفح الافتراضي بدلاً منها.

الاستعمال:
    python desktop.py                # نافذة مكتبية
    python desktop.py --browser      # فتح في المتصفح الافتراضي
    python desktop.py --check        # اختبار سريع: تشغيل الخادم والتحقق ثم الخروج
    python desktop.py --port 8123    # منفذ محدّد

التجميع إلى ملف تنفيذي (Windows/Linux/macOS):
    python scripts/build_desktop.py
"""
import argparse
import os
import secrets
import socket
import sys
import threading
import time
import urllib.request

APP_TITLE = "dalili — التكوين المهني"


def _utf8_stdio() -> None:
    """الطرفية على Windows قد تستعمل cp1252 (تفشل مع العربية/الرموز) — نحوّلها إلى UTF-8"""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


_utf8_stdio()


def _free_port() -> int:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def _wait_for_server(url: str, timeout: float = 45.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as r:
                if r.status == 200:
                    return True
        except Exception:
            time.sleep(0.25)
    return False


def _ensure_paths() -> None:
    """عند التجميع (PyInstaller) نتأكد أن جذر الحزمة داخل مسار الاستيراد"""
    if getattr(sys, "frozen", False):
        base = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
        if base not in sys.path:
            sys.path.insert(0, base)


def _read_or_create(path: str, factory) -> str:
    """قراءة قيمة من ملف (أو إنشائه بأذونات 0600) — لتخزين أسرار محلية بدون كتابتها في الكود"""
    if not os.path.exists(path):
        value = factory()
        with open(path, "w", encoding="utf-8") as f:
            f.write(value)
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
    with open(path, encoding="utf-8") as f:
        return f.read().strip()


def _bootstrap_local_secrets() -> None:
    """
    نسخة الحاسوب تعمل محلياً بدون Vercel: نولّد مرّة واحدة (ونحفظ في مجلد بيانات
    المستخدم) مفتاح الجلسات ورمز الدخول الرئيسي — لا أسرار مضمّنة في الكود.
    """
    if os.environ.get("MASTER_PASSCODE") and os.environ.get("SECRET_KEY"):
        return
    from app.database import data_dir

    folder = data_dir()
    secret_file = os.path.join(folder, "secret.key")
    code_file = os.path.join(folder, "master_passcode.txt")
    os.environ.setdefault("SECRET_KEY", _read_or_create(secret_file, lambda: secrets.token_urlsafe(32)))
    code = _read_or_create(code_file, lambda: secrets.token_urlsafe(9))
    os.environ.setdefault("MASTER_PASSCODE", code)
    print(f"🔑 رمز الدخول الرئيسي المحلي: {code}")
    print(f"   (محفوظ في: {code_file} — يمكن تغييره أو ضبط MASTER_PASSCODE في البيئة)")


def main() -> int:
    parser = argparse.ArgumentParser(description="dalili — تطبيق الحاسوب")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=0, help="0 = منفذ حرّ تلقائي")
    parser.add_argument("--browser", action="store_true", help="فتح في المتصفح الافتراضي")
    parser.add_argument("--check", action="store_true", help="اختبار التشغيل ثم الخروج")
    args = parser.parse_args()

    _ensure_paths()
    os.environ.setdefault("DALILI_DESKTOP", "1")
    _bootstrap_local_secrets()

    port = args.port or _free_port()
    host = args.host
    url = f"http://{host}:{port}"

    import uvicorn

    # استيراد صريح لحزمة التطبيق (يضمن تضمينها عند التجميع بـ PyInstaller)
    from app.main import app as fastapi_app

    config = uvicorn.Config(
        fastapi_app,
        host=host,
        port=port,
        log_level="warning",
        access_log=False,
    )
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    if not _wait_for_server(f"{url}/api/status"):
        print("❌ تعذّر تشغيل الخادم المحلي", file=sys.stderr)
        return 1

    if args.check:
        print(f"✅ dalili يعمل على {url}")
        server.should_exit = True
        thread.join(timeout=10)
        return 0

    if args.browser:
        import webbrowser

        webbrowser.open(url)
        print(f"🌐 dalili يعمل على {url} — اضغط Ctrl+C للإيقاف")
        try:
            while thread.is_alive():
                time.sleep(0.5)
        except KeyboardInterrupt:
            pass
        server.should_exit = True
        return 0

    try:
        import webview  # pywebview
    except ImportError:
        print("⚠️ pywebview غير مثبّتة (pip install pywebview) — سيُفتح المتصفح بدلاً منها")
        import webbrowser

        webbrowser.open(url)
        try:
            while thread.is_alive():
                time.sleep(0.5)
        except KeyboardInterrupt:
            pass
        server.should_exit = True
        return 0

    webview.create_window(APP_TITLE, url, width=1200, height=820, min_size=(380, 620))
    try:
        webview.start()
    finally:
        server.should_exit = True
        thread.join(timeout=10)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
