#!/usr/bin/env python3
"""
اختبار سيناريو الأستاذ كاملاً على الرابط الحيّ (E2E).

يتحقّق ممّا يلي على تطبيق منشور (Vercel + Neon):
  1) التطبيق للأساتذة فقط: كل الصفحات تتطلّب دخولاً، ولا توجد مسارات للطلاب/التسجيل.
  2) الرمز الرئيسي دائم (يعمل مرّات عديدة) وليس لمرّة واحدة.
  3) الأستاذ يُدخل التخصص + المادة فقط، والذكاء الاصطناعي يولّد دليل المتربص و/أو الدرس لحظياً.
  4) المحتوى يُخزَّن ويُعرض في لوحة التحكم داخل المجلد الصحيح:
       - «مجلد الدليل — دليل المتربص» للأدلة
       - «مجلد الدروس» للدروس (منفصل تماماً)
  5) صاحب الرمز الرئيسي وحده يولّد رموزاً جديدة من /passcode/new، والأستاذ العادي يُمنَع،
     وكل رمز لمرّة واحدة فقط.

الاستعمال:
    python scripts/e2e_live.py https://dalili-hamozo28.vercel.app --code hamozo28
    python scripts/e2e_live.py <url> --code <owner> --keep        # لا تحذف المحتوى المُولَّد
    python scripts/e2e_live.py <url> --code <owner> --spec "الإلكترونيك" --subject "الدارات المنطقية"
"""
from __future__ import annotations

import argparse
import os
import re
import time
from urllib.parse import parse_qs, urlparse

import requests

OK, NO, INFO = "✅", "❌", "ℹ️"

GUIDE_SECTION_RE = re.compile(r"مجلد الدليل — دليل المتربص \((\d+)\)")
LESSON_SECTION_RE = re.compile(r"مجلد الدروس \((\d+)\)")


class Checker:
    def __init__(self) -> None:
        self.failures: list[str] = []
        self.passed = 0

    def check(self, cond: bool, title: str, detail: str = "") -> bool:
        if cond:
            self.passed += 1
            print(f"{OK} {title}" + (f" — {detail}" if detail else ""))
        else:
            self.failures.append(title)
            print(f"{NO} {title}" + (f" — {detail}" if detail else ""))
        return cond

    def summary(self) -> int:
        print("\n" + "═" * 60)
        if self.failures:
            print(f"{NO} فشل {len(self.failures)} من {self.passed + len(self.failures)} فحصاً:")
            for f in self.failures:
                print("   -", f)
            return 1
        print(f"{OK} نجحت كل الفحوص ({self.passed})")
        return 0


def _send(session, method: str, url: str, retries: int = 3, timeout: int = 95, **kw):
    """طلب مع إعادة محاولة قصيرة عند أخطاء الشبكة (يحافظ على كوكي الجلسة)"""
    last: Exception | None = None
    for attempt in range(retries):
        try:
            return session.request(method, url, timeout=timeout, **kw)
        except requests.RequestException as e:  # pragma: no cover - شبكة
            last = e
            time.sleep(2 * (attempt + 1))
    raise last  # type: ignore[misc]


def _req(method: str, url: str, **kw):
    """طلب بدون جلسة (زائر)"""
    return _send(requests, method, url, **kw)


def _s(session, method: str, url: str, **kw):
    """طلب بجلسة (يحفظ الكوكي بين الطلبات)"""
    return _send(session, method, url, **kw)


def _text_height(html: str) -> int:
    return len(re.sub(r"<[^>]+>", " ", html))


def _split_dashboard(html: str) -> tuple[str, str]:
    """تقسيم لوحة التحكم إلى قسم مجلد الدليل وقسم مجلد الدروس"""
    i_guide = html.find("مجلد الدليل — دليل المتربص")
    i_lesson = html.find("مجلد الدروس (")
    return html[i_guide:i_lesson if i_lesson > i_guide else len(html)], html[i_lesson:]


def main() -> int:
    ap = argparse.ArgumentParser(description="اختبار سيناريو الأستاذ على الرابط الحيّ")
    ap.add_argument("base", help="رابط التطبيق المنشور")
    ap.add_argument("--code", default=os.environ.get("MASTER_PASSCODE") or "hamozo28", help="الرمز الرئيسي الدائم")
    ap.add_argument("--spec", default="الإلكترونيك", help="تخصص للتوليد")
    ap.add_argument("--lesson-spec", default="الخياطة", help="تخصص ثانٍ لتوليد الدرس")
    ap.add_argument("--subject", default="الدارات المنطقية", help="مادة الدليل")
    ap.add_argument("--lesson-subject", default="أخذ المقاسات", help="مادة الدرس")
    ap.add_argument("--keep", action="store_true", help="إبقاء المحتوى المُولَّد في القاعدة")
    args = ap.parse_args()

    base = args.base.rstrip("/")
    c = Checker()
    print(f"\n🔎 اختبار سيناريو الأستاذ على: {base}")
    print("═" * 60)

    # ── 1) الحالة العامة ────────────────────────────────────────────────
    print("\n① حالة التطبيق والاتصالات")
    r = _req("GET", f"{base}/api/status")
    st = r.json() if r.status_code == 200 else {}
    db = st.get("database", {})
    ai = st.get("ai", {})
    c.check(r.status_code == 200, "GET /api/status", f"HTTP {r.status_code}")
    c.check(db.get("backend") == "postgresql" and db.get("connected") is True,
            "قاعدة البيانات Neon/PostgreSQL متصلة", str(db))
    print(f"{INFO} مزوّدو الذكاء الاصطناعي: provider={ai.get('provider')} | chain={ai.get('chain')}")
    if ai.get("provider") == "builtin":
        print(f"{NO} لا يوجد مزوّد AI حقيقي — التوليد سيقع على المولد المدمج (ليس ذكاءً اصطناعياً)")

    # ── 2) للأساتذة فقط ─────────────────────────────────────────────────
    print("\n② التطبيق خاص بالأساتذة فقط")
    spec = _req("GET", f"{base}/openapi.json").json()
    paths = sorted(spec.get("paths", {}))
    student_like = [p for p in paths if re.search(r"student|eleve|élève|apprenant|signup|register|inscription", p, re.I)]
    c.check(not student_like, "لا توجد مسارات للطلاب/التسجيل", f"{len(paths)} مساراً: {', '.join(paths[:14])}…")
    for path in ("/dashboard", "/passcodes", "/view/guide/1", "/view/lesson/1", "/edit/guide/1"):
        r = _req("GET", f"{base}{path}", allow_redirects=False)
        c.check(r.status_code == 302 and "/login" in r.headers.get("location", ""),
                f"زائر غير مسجّل: GET {path} → إعادة توجيه للدخول", f"HTTP {r.status_code} → {r.headers.get('location')}")
    r = _req("POST", f"{base}/passcode/new", allow_redirects=False)
    c.check(r.status_code == 302 and "/login" in r.headers.get("location", ""),
            "زائر غير مسجّل: POST /passcode/new مرفوض", f"HTTP {r.status_code} → {r.headers.get('location')}")
    home = _req("GET", f"{base}/", allow_redirects=False)
    c.check(home.status_code == 302 and home.headers.get("location") == "/login",
            "الصفحة الرئيسية / تُحوّل إلى /login", f"HTTP {home.status_code} → {home.headers.get('location')}")

    # ── 3) دخول المالك (الرمز الدائم) ───────────────────────────────────
    print("\n③ دخول صاحب الرمز الرئيسي (دائم، ليس لمرّة واحدة)")
    owner = requests.Session()
    r = _s(owner, "POST", f"{base}/login", data={"code": args.code}, allow_redirects=False)
    c.check(r.status_code == 302 and r.headers.get("location") == "/dashboard",
            f"POST /login بالرمز {args.code}", f"HTTP {r.status_code} → {r.headers.get('location')}")
    dash = _s(owner, "GET", f"{base}/dashboard")
    c.check(dash.status_code == 200 and "لوحة الأساتذة" in dash.text,
            "لوحة الأساتذة معروضة بعد الدخول", f"HTTP {dash.status_code} — {len(dash.text)} بايت")

    # دخول ثانٍ بنفس الرمز في جلسة جديدة = يثبت أنه دائم
    r2 = _req("POST", f"{base}/login", data={"code": args.code}, allow_redirects=False)
    c.check(r2.status_code == 302 and r2.headers.get("location") == "/dashboard",
            "الرمز نفسه يعمل مرّة ثانية (جلسة جديدة) → دائم", f"HTTP {r2.status_code}")

    c.check("+ إنشاء رمز دخول" in dash.text, "لوحة المالك تُظهر زرّ إنشاء رمز دخول")

    before_guides = int(GUIDE_SECTION_RE.search(dash.text).group(1)) if GUIDE_SECTION_RE.search(dash.text) else -1
    before_lessons = int(LESSON_SECTION_RE.search(dash.text).group(1)) if LESSON_SECTION_RE.search(dash.text) else -1
    print(f"{INFO} قبل التوليد: مجلد الدليل = {before_guides} | مجلد الدروس = {before_lessons}")

    # ── 4) توليد الدليل (التخصص + المادة فقط) ───────────────────────────
    print("\n④ توليد «دليل المتربص» — التخصص + المادة فقط")
    t0 = time.time()
    r = _s(owner, "POST", f"{base}/generate",
             data={"kind": "guide", "specialization": args.spec, "subject_name": args.subject},
             allow_redirects=False, timeout=95)
    guide_secs = round(time.time() - t0, 1)
    loc = r.headers.get("location", "")
    q = parse_qs(urlparse(loc).query)
    c.check(r.status_code == 302 and q.get("ok") == ["generated"] and q.get("type") == ["guide"],
            "POST /generate kind=guide", f"HTTP {r.status_code} → {loc[:120]}")
    guide_src = (q.get("src") or [""])[0]
    guide_id = int((q.get("id") or ["0"])[0])
    guide_title = (q.get("title") or [""])[0]
    print(f"{INFO} المصدر: {guide_src} | الزمن: {guide_secs}s | id={guide_id} | العنوان: {guide_title!r}")
    c.check(guide_src in ("gemini", "free"), "الدليل مُولَّد بالذكاء الاصطناعي (وليس المولد المدمج)", f"src={guide_src}")
    c.check(guide_secs >= 2.0, "التوليد حدث لحظياً أثناء الطلب (زمن نداء AI)", f"{guide_secs}s")

    # ── 5) توليد الدرس ──────────────────────────────────────────────────
    print("\n⑤ توليد «درس التكوين المهني» — التخصص + المادة فقط")
    t0 = time.time()
    r = _s(owner, "POST", f"{base}/generate",
             data={"kind": "lesson", "specialization": args.lesson_spec, "subject_name": args.lesson_subject},
             allow_redirects=False, timeout=95)
    lesson_secs = round(time.time() - t0, 1)
    loc = r.headers.get("location", "")
    q = parse_qs(urlparse(loc).query)
    c.check(r.status_code == 302 and q.get("ok") == ["generated"] and q.get("type") == ["lesson"],
            "POST /generate kind=lesson", f"HTTP {r.status_code} → {loc[:120]}")
    lesson_src = (q.get("src") or [""])[0]
    lesson_id = int((q.get("id") or ["0"])[0])
    lesson_title = (q.get("title") or [""])[0]
    print(f"{INFO} المصدر: {lesson_src} | الزمن: {lesson_secs}s | id={lesson_id} | العنوان: {lesson_title!r}")
    c.check(lesson_src in ("gemini", "free"), "الدرس مُولَّد بالذكاء الاصطناعي (وليس المولد المدمج)", f"src={lesson_src}")
    c.check(lesson_secs >= 2.0, "التوليد حدث لحظياً أثناء الطلب (زمن نداء AI)", f"{lesson_secs}s")

    st2 = _req("GET", f"{base}/api/status").json().get("ai", {})
    if st2.get("last_fallback"):
        print(f"{INFO} سبب آخر تراجع إلى المولد المدمج: {st2['last_fallback']}")
    if st2.get("gemini", {}).get("last_error"):
        print(f"{INFO} آخر خطأ من Gemini: {st2['gemini']['last_error'][:160]}")

    # ── 6) التخزين والعرض في المجلدين المنفصلين ─────────────────────────
    print("\n⑥ التخزين والعرض في لوحة التحكم (مجلدان منفصلان)")
    dash2 = _s(owner, "GET", f"{base}/dashboard")
    html = dash2.text
    after_guides = int(GUIDE_SECTION_RE.search(html).group(1)) if GUIDE_SECTION_RE.search(html) else -1
    after_lessons = int(LESSON_SECTION_RE.search(html).group(1)) if LESSON_SECTION_RE.search(html) else -1
    c.check(after_guides == before_guides + 1, "عدد أدلة «مجلد الدليل» زاد بمقدار 1",
            f"{before_guides} → {after_guides}")
    c.check(after_lessons == before_lessons + 1, "عدد دروس «مجلد الدروس» زاد بمقدار 1",
            f"{before_lessons} → {after_lessons}")

    guide_html, lesson_html = _split_dashboard(html)
    c.check(guide_title in guide_html, "عنوان الدليل يظهر داخل «مجلد الدليل»", guide_title)
    c.check(f"/view/guide/{guide_id}" in guide_html, "رابط عرض الدليل داخل «مجلد الدليل»", f"/view/guide/{guide_id}")
    c.check(lesson_title in lesson_html, "عنوان الدرس يظهر داخل «مجلد الدروس»", lesson_title)
    c.check(f"/view/lesson/{lesson_id}" in lesson_html, "رابط عرض الدرس داخل «مجلد الدروس»", f"/view/lesson/{lesson_id}")
    c.check(f"/view/guide/{guide_id}" not in lesson_html and f"/view/lesson/{lesson_id}" not in guide_html,
            "المجلدان منفصلان: لا تسرّب بين قائمة الأدلة وقائمة الدروس")

    # ── 7) صفحة العرض ───────────────────────────────────────────────────
    print("\n⑦ عرض المحتوى المُولَّد")
    vg = _s(owner, "GET", f"{base}/view/guide/{guide_id}")
    h2g, h3g = vg.text.count("<h2"), vg.text.count("<h3")
    text_len_g = _text_height(vg.text)
    c.check(vg.status_code == 200 and h2g >= 6 and h3g >= 4 and text_len_g > 3000,
            "صفحة الدليل تُعرض بمحتوى كامل", f"HTTP {vg.status_code} — h2={h2g}, h3={h3g}, نص≈{text_len_g} حرفاً")
    c.check(args.subject in vg.text, "المحتوى مرتبط بالمادة المطلوبة", args.subject)

    vl = _s(owner, "GET", f"{base}/view/lesson/{lesson_id}")
    h2l, h3l = vl.text.count("<h2"), vl.text.count("<h3")
    text_len_l = _text_height(vl.text)
    c.check(vl.status_code == 200 and h3l >= 4 and text_len_l > 1000,
            "صفحة الدرس تُعرض بمحتوى كامل", f"HTTP {vl.status_code} — h2={h2l}, h3={h3l}, نص≈{text_len_l} حرفاً")
    c.check(args.lesson_subject in vl.text, "الدرس مرتبط بالمادة المطلوبة", args.lesson_subject)

    # ── 8) الرموز: المالك وحده يولّدها، ولمرّة واحدة ─────────────────────
    print("\n⑧ رموز الأساتذة: المالك وحده يولّدها + لمرّة واحدة")
    r = _s(owner, "POST", f"{base}/passcode/new", allow_redirects=False)
    loc = r.headers.get("location", "")
    new_code = parse_qs(urlparse(loc).query).get("newcode", [""])[0]
    c.check(r.status_code == 302 and len(new_code) >= 8,
            "المالك (hamozo28) أنشأ رمزاً جديداً من /passcode/new", f"رمز بطول {len(new_code)}")
    codes_page = _s(owner, "GET", f"{base}/passcodes")
    c.check(codes_page.status_code == 200 and new_code in codes_page.text,
            "الرمز الجديد يظهر في صفحة /passcodes للمالك")

    # أستاذ عادي: يدخل بالرمز لمرّة واحدة ثم يُمنع من توليد الرموز
    teacher = requests.Session()
    r = _s(teacher, "POST", f"{base}/login", data={"code": new_code}, allow_redirects=False)
    c.check(r.status_code == 302 and r.headers.get("location") == "/dashboard",
            "أستاذ عادي دخل برمزه لمرّة واحدة", f"HTTP {r.status_code}")
    tdash = _s(teacher, "GET", f"{base}/dashboard")
    c.check("+ إنشاء رمز دخول" not in tdash.text and "فقط صاحب الرمز الرئيسي" in tdash.text,
            "لوحة الأستاذ العادي لا تُظهر زرّ إنشاء الرموز")
    r = _s(teacher, "POST", f"{base}/passcode/new", allow_redirects=False)
    c.check(r.status_code == 302 and r.headers.get("location") == "/dashboard?err=notmaster",
            "الأستاذ العادي يُمنع من POST /passcode/new", f"→ {r.headers.get('location')}")
    r = _s(teacher, "GET", f"{base}/passcodes", allow_redirects=False)
    c.check(r.status_code == 302 and r.headers.get("location") == "/dashboard?err=notmaster",
            "الأستاذ العادي يُمنع من /passcodes", f"→ {r.headers.get('location')}")

    r = _req("POST", f"{base}/login", data={"code": new_code}, allow_redirects=True)
    c.check("غير صحيح" in r.text, "الرمز العادي لا يعمل مرّة ثانية (للمرّة الواحدة فقط)")

    # ── 9) تنظيف (اختياري) ──────────────────────────────────────────────
    if not args.keep:
        print("\n⑨ تنظيف المحتوى التجريبي")
        for kind, item_id in (("guide", guide_id), ("lesson", lesson_id)):
            r = _s(owner, "POST", f"{base}/delete/{kind}/{item_id}", allow_redirects=False)
            gone = _s(owner, "GET", f"{base}/view/{kind}/{item_id}")
            c.check(r.status_code == 302 and gone.status_code == 404,
                    f"حُذف {kind}#{item_id} بعد الاختبار", f"view → HTTP {gone.status_code}")
    else:
        print("\n⑨ تم إبقاء المحتوى المُولَّد في قاعدة البيانات (--keep)")
        print(f"   دليل #{guide_id}: {base}/view/guide/{guide_id}")
        print(f"   درس #{lesson_id}: {base}/view/lesson/{lesson_id}")

    return c.summary()


if __name__ == "__main__":
    raise SystemExit(main())
