"""
مساعدات التخصصات والمواد (Slugs + get_or_create)

الهدف: التخصص والمادة يُدخلهما الأستاذ كنص حر (عربي/فرنسي)، فنولّد لهما
معرّفاً نصياً (slug) آمناً، ونمنع التكرار:
  - التخصص: فريد بالاسم المُطبَّع.
  - المادة: فريدة **داخل التخصص** — يمكن أن توجد «ضبط المحرك» في تخصص
    الميكانيك وفي تخصص آخر مستقل تماماً (كل مادة تخص تخصصها).
"""
import re
import unicodedata

from sqlalchemy import func
from sqlalchemy.orm import Session

from .models import Specialization, Subject


def normalize_slug(text: str, max_len: int = 80) -> str:
    """تحويل نص حر (عربي/فرنسي/إنجليزي) إلى slug آمن للاستعمال في الروابط"""
    t = unicodedata.normalize("NFKC", (text or "")).strip().lower()
    t = re.sub(r"[\s_]+", "-", t)
    t = re.sub(r"[^\w\u0600-\u06FF-]+", "", t)
    t = re.sub(r"-{2,}", "-", t).strip("-")
    return (t or "item")[:max_len]


def _unique_slug(db: Session, model, candidate: str, max_len: int = 120) -> str:
    """إرجاع slug غير مستعمل في الجدول (يضيف -2، -3 ... عند التعارض)"""
    slug = candidate[:max_len]
    i = 2
    while db.query(model).filter(model.slug == slug).first():
        suffix = f"-{i}"
        slug = candidate[: max_len - len(suffix)] + suffix
        i += 1
    return slug


def get_or_create_specialization(db: Session, name: str) -> Specialization:
    """العثور على التخصص بالاسم (بدون حساسية لحالة الأحرف) أو إنشاؤه"""
    name = (name or "").strip()
    if not name:
        raise ValueError("اسم التخصص فارغ")

    spec = (
        db.query(Specialization)
        .filter(func.lower(Specialization.name) == name.lower())
        .first()
    )
    if spec:
        return spec

    spec = Specialization(
        name=name,
        slug=_unique_slug(db, Specialization, normalize_slug(name)),
        description="",
        icon="📘",
        order=db.query(Specialization).count(),
    )
    db.add(spec)
    db.flush()
    return spec


def get_or_create_subject(db: Session, spec: Specialization, name: str) -> Subject:
    """العثور على المادة داخل التخصص أو إنشاؤها (اسم المادة فريد داخل التخصص)"""
    name = (name or "").strip()
    if not name:
        raise ValueError("اسم المادة فارغ")

    subject = (
        db.query(Subject)
        .filter(Subject.specialization_id == spec.id)
        .filter(func.lower(Subject.name) == name.lower())
        .first()
    )
    if subject:
        return subject

    # slug المادة يبدأ بـ slug التخصص حتى لا يتعارض مع مادة بنفس الاسم في تخصص آخر
    base = f"{spec.slug}--{normalize_slug(name, max_len=70)}"
    subject = Subject(
        specialization_id=spec.id,
        name=name,
        slug=_unique_slug(db, Subject, base),
        description="",
        icon="📚",
        order=db.query(Subject).filter(Subject.specialization_id == spec.id).count(),
    )
    db.add(subject)
    db.flush()
    return subject
