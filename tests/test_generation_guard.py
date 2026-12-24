"""
اختبارات حارس جودة التوليد (quality guard)

المزوّدات المجانية تحدّ من عدد الرموز، فقد تعيد مقدمةً مقطوعة. الحارس يرفض
المحتوى الناقص ويعود إلى المولد المدمج حتى يحصل الأستاذ على محتوى كامل دائماً.
"""
import app.ai_api as ai_api
from app import ai_generator


def _fake_ai(monkeypatch, title: str, content: str, provider: str = "free"):
    monkeypatch.setattr(ai_api, "is_available", lambda: True)
    monkeypatch.setattr(ai_api, "active_provider", lambda: provider)
    monkeypatch.setattr(ai_api, "generate_guide_full", lambda spec, subject: (title, content))
    monkeypatch.setattr(ai_api, "generate_lesson_simple", lambda spec, subject: (title, content))


def test_looks_complete_rejects_truncated_guide():
    short = "<h2>المقدمة</h2><p>نص مقطوع</p>"
    assert ai_generator.looks_complete("guide", short) is False


def test_looks_complete_accepts_full_guide():
    full = "".join(f"<h2>الفصل {i}</h2><p>{'محتوى ' * 400}</p>" for i in range(1, 9))
    assert ai_generator.looks_complete("guide", full) is True


def test_looks_complete_accepts_full_lesson():
    lesson = ("<h2>درس</h2><h3>الأهداف</h3><ul>" + "<li>هدف تعليمي مهم</li>" * 40 + "</ul>"
              "<h3>الخلاصة</h3><p>ملخص</p>")
    assert ai_generator.looks_complete("lesson", lesson) is True


def test_guide_falls_back_to_builtin_when_ai_content_is_truncated(monkeypatch):
    _fake_ai(monkeypatch, "دليل ناقص", "<h2>المقدمة</h2><p>نص قصير جداً</p>")
    title, content, src = ai_generator.generate_guide_ex("الإلكترونيك", "الدارات المنطقية")
    assert src == "builtin"
    assert len(content) > 3000
    assert ai_generator.last_ai_skip()  # يوجد سبب مسجَّل للتشخيص


def test_guide_uses_ai_content_when_complete(monkeypatch):
    content = "".join(f"<h2>الفصل {i}</h2><p>{'شرح مفصل للمفاهيم ' * 200}</p>" for i in range(1, 9))
    _fake_ai(monkeypatch, "دليل الذكاء الاصطناعي", content)
    title, got, src = ai_generator.generate_guide_ex("الإلكترونيك", "الدارات المنطقية")
    assert src == "free" and title == "دليل الذكاء الاصطناعي" and got == content


def test_lesson_falls_back_when_ai_content_is_too_short(monkeypatch):
    _fake_ai(monkeypatch, "درس", "<h3>الأهداف</h3><ul><li>هدف</li></ul>")
    _title, content, src = ai_generator.generate_lesson_ex("الإلكترونيك", "الدارات المنطقية")
    assert src == "builtin"
    assert len(content) > 300


def test_lesson_uses_ai_content_when_complete(monkeypatch):
    content = ("<h2>درس الدارات</h2><h3>الأهداف</h3><ul>" + "<li>هدف تعليمي</li>" * 40 + "</ul>"
               "<h3>الخلاصة</h3><p>ملخص الدرس</p>")
    _fake_ai(monkeypatch, "درس الدارات", content)
    _title, got, src = ai_generator.generate_lesson_ex("الإلكترونيك", "الدارات المنطقية")
    assert src == "free" and got == content
