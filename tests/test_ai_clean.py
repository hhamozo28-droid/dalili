"""اختبارات تنظيف ردّ الذكاء الاصطناعي (ai_api._clean_llm_html و _title_from_content)"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from app.ai_api import _clean_llm_html, _title_from_content  # noqa: E402


def test_strips_markdown_fence_and_prose():
    raw = 'بصفتي أستاذاً...\n\n以下是代码：\n\n```html\n<!DOCTYPE html>\n<html dir="rtl"><head><title>x</title></head>\n<body>\n<h2>المقدمة</h2>\n<p>نص عربي</p>\n</body></html>\n```\nشكراً'
    out = _clean_llm_html(raw)
    assert out.startswith("<h2>المقدمة</h2>")
    assert out.endswith("</p>")
    assert "```" not in out and "DOCTYPE" not in out and "<body" not in out
    assert "بصفتي" not in out and "以下" not in out and "شكراً" not in out


def test_repairs_truncated_output():
    raw = '<h2>الفصل الأول</h2>\n<div class="worksheet">\n<h3>ورقة تدريب 01</h3><p>نص مقطوع في <b'
    out = _clean_llm_html(raw)
    assert "<b" not in out            # الوسم الناقص حُذف
    assert out.count("<div") == out.count("</div>")  # الحاوية أُغلقت
    assert out.count("<p>") == out.count("</p>")
    assert "<p>نص مقطوع في" in out


def test_plain_html_without_wrappers_is_preserved():
    raw = "<h3>الأهداف</h3><ul><li>هدف</li></ul>"
    assert _clean_llm_html(raw) == raw


def test_title_prefers_h1_then_non_generic_h2():
    assert _title_from_content("<h1>دليل ضبط المحرك</h1><h2>المقدمة</h2>", "f") == "دليل ضبط المحرك"
    # «المقدمة» عنوان عام → نتجاهله ونستعمل البديل
    assert _title_from_content("<h2>المقدمة</h2><p>...</p>", "دليل المتربص في ضبط المحرك") == "دليل المتربص في ضبط المحرك"
    assert _title_from_content("<h2>المقدمة</h2><h2>السلامة المهنية</h2>", "f") == "السلامة المهنية"


def test_title_ignores_chapter_headings():
    # «الفصل الأول» عنوان فصل داخلي وليس عنوان الدليل كله
    fallback = "دليل المتربص في الدارات المنطقية — الإلكترونيك"
    assert _title_from_content("<h2>المقدمة</h2><h2>الفصل الأول</h2>", fallback) == fallback
    assert _title_from_content("<h2>المقدمة</h2><h2>الفصل 2: البوابات</h2>", fallback) == fallback
    assert _title_from_content("<h2>المقدمة</h2><h2>البوابات المنطقية</h2>", fallback) == "البوابات المنطقية"
