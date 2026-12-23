"""
اتصال بقاعدة البيانات
يدعم PostgreSQL (Neon / Vercel) و SQLite (للتطوير المحلي)

- محلياً: SQLite في data/dalili.db
- على Vercel: عيّن DATABASE_URL (Neon) وسيتم تحويلها تلقائياً إلى
  postgresql+psycopg:// مع sslmode=require
"""
import os
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker
from sqlalchemy.pool import NullPool

DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()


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


if DATABASE_URL:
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
    # SQLite — للتطوير المحلي
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    DB_PATH = os.path.join(BASE_DIR, "data", "dalili.db")
    # إنشاء مجلد data تلقائياً إذا لم يكن موجوداً (وإلا يفشل SQLite)
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    engine = create_engine(
        f"sqlite:///{DB_PATH}",
        connect_args={"check_same_thread": False},
    )


def db_backend() -> str:
    """نوع قاعدة البيانات المستعملة — للتشخيص فقط"""
    return "postgresql" if str(engine.url).startswith("postgresql") else "sqlite"


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def run_migrations():
    """إضافة columns جديدة للجداول الموجودة"""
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
