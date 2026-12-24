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


def _full_guide() -> str:
    """دليل كامل البنية: 8 فصول + 4 أوراق تدريب + حالتان تطبيقيتان + بطاقة مهارية"""
    chapters = "".join(f"<h2>الفصل {i}</h2><p>{'محتوى ' * 120}</p>" for i in range(1, 9))
    worksheets = "".join(f'<div class="worksheet"><h3>ورقة تدريب 0{i}</h3><p>{"تمرين " * 30}</p></div>'
                         for i in range(1, 5))
    cases = "".join(f'<div class="case"><h3>حالة تطبيقية 0{i}</h3><p>{"وضعية " * 30}</p></div>'
                    for i in range(1, 3))
    skills = '<div class="skill-card"><h3>بطاقة مهارية 01</h3><p>مهارة</p></div>'
    return chapters + worksheets + cases + skills


def _full_lesson() -> str:
    """درس كامل: الأهداف + المفاهيم + الشرح + التطبيقات + التمرين + الخلاصة + تقييم ذاتي"""
    return ("<h2>درس الدارات</h2>"
            "<h3>الأهداف التعلّمية</h3><ul>" + "<li>هدف تعليمي مهم</li>" * 15 + "</ul>"
            "<h3>المفاهيم الأساسية</h3><ul><li>مفهوم: تعريف</li></ul>"
            "<h3>الشرح التفصيلي</h3><p>" + "شرح مفصل للموضوع " * 40 + "</p>"
            "<h3>التطبيقات العملية</h3><ol><li>تطبيق</li></ol>"
            "<h3>تمرين تطبيقي</h3><p>وضعية</p>"
            "<h3>الخلاصة</h3><p>ملخص الدرس</p>"
            "<h3>تقييم ذاتي</h3><ul><li>أستطيع أن…</li></ul>")


def test_looks_complete_accepts_full_guide():
    assert ai_generator.looks_complete("guide", _full_guide()) is True


def test_looks_complete_rejects_guide_without_worksheets():
    # دليل «مقطوع»: 8 فصول بلا أوراق تدريب/حالات/بطاقات مهارية (كما تفعل النماذج التي تتوقّف مبكراً)
    truncated = "".join(f"<h2>الفصل {i}</h2><p>{'محتوى ' * 400}</p>" for i in range(1, 9))
    assert ai_generator.looks_complete("guide", truncated) is False


def test_looks_complete_rejects_foreign_script():
    broken = _full_guide() + "<p>результат obtenu</p>"
    assert ai_generator.looks_complete("guide", broken) is False


def test_looks_complete_accepts_full_lesson():
    assert ai_generator.looks_complete("lesson", _full_lesson()) is True


def test_looks_complete_rejects_lesson_missing_sections():
    thin = "<h2>درس</h2><h3>الأهداف</h3><ul>" + "<li>هدف</li>" * 120 + "</ul>"
    assert ai_generator.looks_complete("lesson", thin) is False


def test_guide_falls_back_to_builtin_when_ai_content_is_truncated(monkeypatch):
    calls = {"n": 0}

    def fake(spec, subject):
        calls["n"] += 1
        return "دليل ناقص", "<h2>المقدمة</h2><p>نص قصير جداً</p>"

    monkeypatch.setattr(ai_api, "is_available", lambda: True)
    monkeypatch.setattr(ai_api, "active_provider", lambda: "free")
    monkeypatch.setattr(ai_api, "generate_guide_full", fake)
    title, content, src = ai_generator.generate_guide_ex("الإلكترونيك", "الدارات المنطقية")
    assert src == "builtin"
    assert len(content) > 3000
    assert ai_generator.last_ai_skip()  # يوجد سبب مسجَّل للتشخيص
    assert calls["n"] == 2  # أُعيدت المحاولة مرّة قبل السقوط إلى المولد المدمج


def test_guide_uses_ai_content_when_complete(monkeypatch):
    content = _full_guide()
    _fake_ai(monkeypatch, "دليل الذكاء الاصطناعي", content)
    title, got, src = ai_generator.generate_guide_ex("الإلكترونيك", "الدارات المنطقية")
    assert src == "free" and title == "دليل الذكاء الاصطناعي" and got == content


def test_lesson_falls_back_when_ai_content_is_too_short(monkeypatch):
    _fake_ai(monkeypatch, "درس", "<h3>الأهداف</h3><ul><li>هدف</li></ul>")
    _title, content, src = ai_generator.generate_lesson_ex("الإلكترونيك", "الدارات المنطقية")
    assert src == "builtin"
    assert len(content) > 300


def test_lesson_uses_ai_content_when_complete(monkeypatch):
    content = _full_lesson()
    _fake_ai(monkeypatch, "درس الدارات", content)
    _title, got, src = ai_generator.generate_lesson_ex("الإلكترونيك", "الدارات المنطقية")
    assert src == "free" and got == content
