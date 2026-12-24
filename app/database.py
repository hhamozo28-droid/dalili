"""
اتصال بقاعدة البيانات
يدعم PostgreSQL (Neon / Vercel) و SQLite (للتطوير المحلي وتطبيق الحاسوب)

- محلياً: SQLite في data/dalili.db
- تطبيق الحاسوب (PyInstaller): SQLite في مجلد بيانات المستخدم
  (Windows: %APPDATA%/dalili — Linux: ~/.local/share/dalili — macOS: ~/Library/Application Support/dalili)
  ويمكن تغييره عبر DALILI_DATA_DIR
- على Vercel: عيّن DATABASE_URL (Neon) وسيتم تحويلها تلقائياً إلى
  postgresql+psycopg:// مع sslmode=require
"""
import os
import sys
import tempfile

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker
from sqlalchemy.pool import NullPool

DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
FROZEN = bool(getattr(sys, "frozen", False))  # يعمل كبرنامج حاسوب مُجمَّع (PyInstaller)


def data_dir() -> str:
    """مجلد البيانات (قاعدة SQLite) — قابل للكتابة دائماً"""
    override = os.environ.get("DALILI_DATA_DIR", "").strip()
    if override:
        os.makedirs(override, exist_ok=True)
        return override
    if os.environ.get("VERCEL") or os.environ.get("AWS_LAMBDA_FUNCTION_NAME"):
        # على Serverless نظام الملفات للقراءة فقط عدا /tmp
        # (مؤقّت: تُفقد البيانات عند إعادة التشغيل — للديمومة عيّن DATABASE_URL من Neon)
        path = os.path.join(tempfile.gettempdir(), "dalili")
        os.makedirs(path, exist_ok=True)
        return path
    if FROZEN:
        # البرنامج المُجمَّع: لا نكتب داخل مجلد التثبيت (قد يكون للقراءة فقط)
        if sys.platform.startswith("win"):
            base = os.environ.get("APPDATA") or os.path.expanduser("~")
        elif sys.platform == "darwin":
            base = os.path.join(os.path.expanduser("~"), "Library", "Application Support")
        else:
            base = os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")
        path = os.path.join(base, "dalili")
    else:
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        path = os.path.join(root, "data")
    os.makedirs(path, exist_ok=True)
    return path


def _normalize_db_url(url: str) -> str:
    """تحويل رابط Neon/Postgres إلى الصيغة التي يفهمها SQLAlchemy + psycopg3"""
    url = url.strip()
    # روابط Neon تبدأ بـ postgresql:// (بدون اسم السائق) — نحوّلها إلى psycopg3
    for prefix in ("postgres://", "postgresql://", "postgresql+psycopg2://"):
        if url.startswith(prefix):
            url = "postgresql+psycopg://" + url[len(prefix):]
            break
    if url.startswith("postgresql+psycopg://") and "sslmode=" not in url:
        sep = "&" if "?" in url else "?"
        url = f"{url}{sep}sslmode=require"
    return url


if DATABASE_URL and not DATABASE_URL.startswith("sqlite"):
    # PostgreSQL — للنشر على Vercel (Neon, Supabase, ...)
    DB_URL = _normalize_db_url(DATABASE_URL)
    serverless = bool(os.environ.get("VERCEL") or os.environ.get("AWS_LAMBDA_FUNCTION_NAME"))
    engine_kwargs = {"pool_pre_ping": True}
    if serverless:
        # على Serverless نفتح اتصالاً لكل طلب ونغلقه (مع Neon pooler)
        engine_kwargs["poolclass"] = NullPool
    else:
        engine_kwargs.update(pool_size=5, max_overflow=10)
    engine = create_engine(DB_URL, **engine_kwargs)
else:
    # SQLite — للتطوير المحلي وتطبيق الحاسوب
    if DATABASE_URL:  # رابط sqlite صريح: sqlite:///path/to/file.db
        DB_URL = DATABASE_URL
    else:
        DB_URL = f"sqlite:///{os.path.join(data_dir(), 'dalili.db')}"
    engine = create_engine(DB_URL, connect_args={"check_same_thread": False})


def db_backend() -> str:
    """نوع قاعدة البيانات المستعملة — للتشخيص فقط"""
    return "postgresql" if str(engine.url).startswith("postgresql") else "sqlite"


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


# فهارس الأداء — تُنشأ على القواعد الموجودة (SQLite و PostgreSQL) بأمان
INDEXES = [
    ("ix_subjects_specialization_id", "subjects", "specialization_id"),
    ("ix_guides_subject_id", "guides", "subject_id"),
    ("ix_lessons_subject_id", "lessons", "subject_id"),
    ("ix_guides_created_at", "guides", "created_at"),
    ("ix_lessons_created_at", "lessons", "created_at"),
    ("ix_passcodes_used", "passcodes", "used"),
]


def ensure_indexes():
    """إنشاء فهارس الأداء إن لم تكن موجودة (idempotent)"""
    from sqlalchemy import text
    for name, table, column in INDEXES:
        try:
            with engine.connect() as conn:
                conn.execute(text(f"CREATE INDEX IF NOT EXISTS {name} ON {table} ({column})"))
                conn.commit()
        except Exception:
            pass


def run_migrations():
    """إضافة columns جديدة للجداول الموجودة + فهارس الأداء"""
    from sqlalchemy import inspect, text
    inspector = inspect(engine)

    # إضافة is_master لجدول passcodes
    try:
        cols = [c["name"] for c in inspector.get_columns("passcodes")]
        if "is_master" not in cols:
            with engine.connect() as conn:
                conn.execute(text("ALTER TABLE passcodes ADD COLUMN is_master BOOLEAN DEFAULT FALSE"))
                conn.commit()
    except Exception:
        pass

    # إضافة kind لجدول extracted_programs (دليل / درس)
    try:
        cols = [c["name"] for c in inspector.get_columns("extracted_programs")]
        if "kind" not in cols:
            with engine.connect() as conn:
                conn.execute(text("ALTER TABLE extracted_programs ADD COLUMN kind VARCHAR(20) DEFAULT 'guide'"))
                conn.commit()
    except Exception:
        pass

    ensure_indexes()

    # إضافة generator لجدولي guides و lessons (مصدر التوليد: gemini / builtin)
    for table in ("guides", "lessons"):
        try:
            cols = [c["name"] for c in inspector.get_columns(table)]
            if "generator" not in cols:
                with engine.connect() as conn:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN generator VARCHAR(20) DEFAULT ''"))
                    conn.commit()
        except Exception:
            pass
