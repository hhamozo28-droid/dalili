#!/usr/bin/env python3
"""
بناء تطبيق dalili كبرنامج حاسوب (ملف تنفيذي واحد) باستعمال PyInstaller.

المتطلبات (مرة واحدة):
    pip install pyinstaller pywebview

الاستعمال:
    python scripts/build_desktop.py            # بناء لل نظام الحالي
    python scripts/build_desktop.py --console  # إظهار نافذة الطرفية (للتشخيص)

النتيجة:
    dist/dalili.exe   (Windows)  |  dist/dalili   (Linux/macOS)

ملاحظة: PyInstaller يبني لكل نظام على حدة — لبناء نسخة Windows شغّل السكربت
على Windows (أو عبر GitHub Actions: .github/workflows/build-desktop.yml).
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _utf8_stdio() -> None:
    """Windows CI يطبع بـ cp1252 فيفشل print مع الرموز التعبيرية — نحوّل الطرفية إلى UTF-8"""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


_utf8_stdio()

# وحدات ثقيلة غير مستعملة في التطبيق — استبعادها يسرّع البناء ويصغّر الملف التنفيذي
_EXCLUDES = [
    "tkinter", "pytest", "ruff", "numpy", "pandas", "matplotlib", "IPython",
]


def main() -> int:
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        print("❌ PyInstaller غير مثبّت. نفّذ: pip install pyinstaller pywebview")
        return 1

    console = "--console" in sys.argv

    args = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean", "--onefile",
        "--name", "dalili",
        "--console" if console else "--windowed",
        # القوالب والملفات الثابتة تُنسخ داخل الحزمة بنفس المسار app/...
        "--add-data", f"{os.path.join(ROOT, 'app', 'templates')}{os.pathsep}app/templates",
        "--add-data", f"{os.path.join(ROOT, 'app', 'static')}{os.pathsep}app/static",
        # استيرادات ديناميكية لا يكتشفها PyInstaller تلقائياً
        "--hidden-import", "uvicorn.logging",
        "--hidden-import", "uvicorn.loops.auto",
        "--hidden-import", "uvicorn.loops.asyncio",
        "--hidden-import", "uvicorn.protocols.http.auto",
        "--hidden-import", "uvicorn.protocols.http.h11_impl",
        "--hidden-import", "uvicorn.protocols.websockets.auto",
        "--hidden-import", "uvicorn.lifespan.on",
        "--hidden-import", "uvicorn.lifespan.off",
        "--hidden-import", "sqlalchemy.dialects.sqlite",
        "--hidden-import", "python_multipart",
        # pywebview (اختيارية) — تُضمَّن إن كانت مثبّتة
        "--collect-submodules", "webview",
        *[arg for mod in _EXCLUDES for arg in ("--exclude-module", mod)],
        "--paths", ROOT,
        os.path.join(ROOT, "desktop.py"),
    ]

    print("🔨 بناء تطبيق الحاسوب:", " ".join(args[2:]))
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
    result = subprocess.run(args, cwd=ROOT, env=env)
    if result.returncode != 0:
        print("❌ فشل البناء")
        return result.returncode

    exe = "dalili.exe" if os.name == "nt" else "dalili"
    print(f"✅ تم البناء: dist/{exe}")
    print("   شغّله مباشرة — قاعدة البيانات تُخزَّن في مجلد بيانات المستخدم.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
