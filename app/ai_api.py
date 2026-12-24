"""
التوصيل بذكاء اصطناعي خارجي — Google Gemini
يُستخدم عند توفر API Key في ملف .env

إذا لم يكن هناك API Key، يعود إلى المولد المدمج (ai_generator.py)
"""
import json
import os
import re

import requests

# ملاحظة: نقرأ المفتاح عند كل نداء (وليس مرة واحدة عند الاستيراد)
# حتى يعمل مع متغيرات بيئة Vercel / Neon بدون إعادة تشغيل.
GEMINI_MODEL_DEFAULT = "gemini-3.8-flash"
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"

# آخر خطأ حدث في الاتصال بـ Gemini — يُعرض في /api/status للتشخيص
_last_error = None

# المزوّد الذي أنتج آخر محتوى فعلياً (gemini | free) — قد يختلف عن أول السلسلة
# عند فشل Gemini (مفتاح غير صالح مثلاً) والانتقال إلى المزوّد المجاني
_last_provider_used = ""


def last_provider() -> str:
    """المزوّد الذي أنتج آخر ردّ فعلياً (وليس أول السلسلة)"""
    return _last_provider_used


def api_key() -> str:
    """مفتاح Gemini (يُقرأ من متغيرات البيئة عند الطلب)"""
    return (os.environ.get("GEMINI_API_KEY") or "").strip()


def model_name() -> str:
    """اسم النموذج — يمكن تغييره عبر GEMINI_MODEL"""
    return (os.environ.get("GEMINI_MODEL") or GEMINI_MODEL_DEFAULT).strip()


def last_error() -> str:
    return _last_error or ""


def provider_chain() -> list:
    """ترتيب مزوّدي الذكاء الاصطناعي المتاحين: gemini → free → builtin"""
    from . import ai_free
    pref = (os.environ.get("AI_PROVIDER") or "auto").strip().lower()
    chain = []
    if pref in ("auto", "gemini") and api_key():
        chain.append("gemini")
    if pref in ("auto", "free", "gemini") and ai_free.enabled():
        chain.append("free")
    chain.append("builtin")
    return chain


def active_provider() -> str:
    return provider_chain()[0]


def _last_skip_reason() -> str:
    """سبب آخر عودة إلى المولد المدمج (محتوان AI ناقص مثلاً) — للتشخيص"""
    try:
        from .ai_generator import last_ai_skip
        return last_ai_skip()
    except Exception:
        return ""


def ai_status() -> dict:
    """حالة مزوّدي الذكاء الاصطناعي — للتشخيص"""
    from . import ai_free
    key = api_key()
    free_st = ai_free.status()
    return {
        # configured = يوجد مزوّد AI حقيقي (Gemini أو الأداة المجانية)
        "configured": active_provider() != "builtin",
        "provider": active_provider(),
        "chain": provider_chain(),
        "gemini": {
            "configured": bool(key),
            # لا نكشف أي جزء من المفتاح في واجهة عامة — نُظهر حالة الضبط فقط
            "key_preview": "مضبوط" if key else "",
            "model": model_name(),
            "endpoint": GEMINI_URL,
            "last_error": last_error(),
        },
        "free": free_st,
        "model": model_name() if api_key() else free_st.get("model", ""),
        "last_fallback": _last_skip_reason(),
    }


def _gemini_timeout() -> int:
    """مهلة نداء Gemini بالثواني (افتراضي 55 لتبقى داخل حدّ Vercel 60 ثانية)"""
    try:
        return max(10, int(os.environ.get("GEMINI_TIMEOUT") or 55))
    except ValueError:
        return 55


def _call_gemini(prompt: str, temperature: float = 0.7, max_tokens: int = 8000) -> str:
    """استدعاء Gemini API مع إعادة محاولة لـ 503"""
    global _last_error
    import time
    key = api_key()
    if not key:
        _last_error = "GEMINI_API_KEY غير مضبوط"
        raise RuntimeError(_last_error)
    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
    }
    data = {
        "model": model_name(),
        "messages": [{"role": "user", "content": prompt}],
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    for attempt in range(5):
        try:
            response = requests.post(GEMINI_URL, headers=headers, json=data, timeout=_gemini_timeout())
            if response.status_code == 503:
                if attempt < 4:
                    time.sleep(3 * (attempt + 1))
                    continue
                raise Exception("Gemini API 503 — النموذج تحت ضغط طلب عالٍ")
            if response.status_code != 200:
                raise Exception(f"Gemini API error: {response.status_code} — {response.text[:300]}")
            result = response.json()
            if isinstance(result, list):
                raise Exception(f"Gemini API returned list: {result[:200]}")
            global _last_provider_used
            if "choices" in result:
                _last_provider_used = "gemini"
                return result["choices"][0]["message"]["content"].strip()
            elif "candidates" in result:
                _last_provider_used = "gemini"
                parts = result["candidates"][0].get("content", {}).get("parts", [])
                return parts[0].get("text", "").strip() if parts else ""
            raise Exception(f"Gemini API unexpected response: {str(result)[:200]}")
        except requests.exceptions.ReadTimeout:
            if attempt < 4:
                time.sleep(3 * (attempt + 1))
                continue
            _last_error = "Gemini API timeout"
            raise Exception(_last_error) from None
        except Exception as e:
            _last_error = f"{type(e).__name__}: {str(e)[:200]}"
            raise RuntimeError(_last_error) from e
    _last_error = "Gemini API exhausted retries"
    raise Exception(_last_error)


def _call_llm(prompt: str, temperature: float = 0.7, max_tokens: int = 8000) -> str:
    """
    نداء موحّد لمزوّد الذكاء الاصطناعي:
      1) Google Gemini إذا كان GEMINI_API_KEY مضبوطاً
      2) الأداة المجانية عبر الرابط (بدون مفتاح) — Pollinations
    """
    global _last_error
    from . import ai_free
    pref = (os.environ.get("AI_PROVIDER") or "auto").strip().lower()

    if pref in ("auto", "gemini") and api_key():
        try:
            return _call_gemini(prompt, temperature, max_tokens)
        except Exception as e:
            _last_error = f"gemini: {str(e)[:200]}"
            if pref == "gemini" or not ai_free.enabled():
                raise

    if pref in ("auto", "free", "gemini") and ai_free.enabled():
        try:
            content = ai_free.call(prompt, temperature, max_tokens)
            global _last_provider_used
            _last_provider_used = "free"
            return content
        except Exception as e:
            _last_error = f"free: {str(e)[:200]}"
            raise

    raise RuntimeError("لا يوجد مزوّد ذكاء اصطناعي متاح (لا مفتاح Gemini ولا أداة مجانية)")


def _extract_title(text: str) -> str:
    """استخراج العنوان من النص"""
    text = text.strip().split("\n")[0].strip()
    text = text.replace("**", "").replace("#", "").strip()
    if len(text) > 60:
        text = text[:57] + "..."
    return text


# ===== تنظيف ردّ الذكاء الاصطناعي =====
# النماذج المجانية غالباً تُحيط الردّ بـ ```html أو تكتب سطوراً قبله (بأي لغة)
# أو ترجع <!DOCTYPE html>... — وهذا يفسد العرض داخل الصفحة. ننظّفه دائماً.

_GENERIC_TITLES = {
    "المقدمة", "مقدمة", "مقدمة عامة", "الفهرس", "فهرس", "المحتويات", "محتوى",
    "العنوان", "دليل المتربص", "الدرس", "درس", "مقدمة الدليل",
    "الخلاصة", "الأهداف", "الأهداف التعلّمية", "المفاهيم الأساسية",
}

# عناوين الفصول ليست عناوين للمحتوى كله (مثل «الفصل الأول» / «الفصل 3»)
_CHAPTER_TITLE_RE = re.compile(r"^الفصل\s+(ال[أ-ي]+|\d+|[٠-٩]+)(\s*[:：\-–].*)?$")

_CONTENT_TAG_RE = re.compile(r"<(h1|h2|h3|h4|div|p|ul|ol|section|table)\b", re.IGNORECASE)


_DANGEROUS_BLOCK_RE = re.compile(
    r"<(script|style|iframe|object|embed)\b[^>]*>.*?</\1\s*>", re.IGNORECASE | re.DOTALL
)
_DANGEROUS_TAG_RE = re.compile(r"</?(script|style|iframe|object|embed|form|input|button)\b[^>]*>", re.IGNORECASE)
_EVENT_ATTR_RE = re.compile(r"""\s+on[a-z]{3,20}\s*=\s*("[^"]*"|'[^']*'|[^\s>]+)""", re.IGNORECASE)
_JS_URL_RE = re.compile(r"""(href|src)\s*=\s*(["']?)\s*javascript:[^"'\s>]*\2""", re.IGNORECASE)
_HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)


def _sanitize_html(text: str) -> str:
    """إزالة ما قد يفسد الصفحة أو يشكّل خطراً من ردّ نموذج خارجي (سكربتات/أنماط/أحداث)"""
    if not text:
        return text
    text = _HTML_COMMENT_RE.sub("", text)
    text = _DANGEROUS_BLOCK_RE.sub("", text)
    text = _DANGEROUS_TAG_RE.sub("", text)
    text = _EVENT_ATTR_RE.sub("", text)
    text = _JS_URL_RE.sub(r"\1=\2#\2", text)
    return text


def _markdown_to_html(text: str) -> str:
    """
    تحويل ردّ Markdown (من بعض النماذج المجانية) إلى HTML بسيط بدل رفضه
    والعودة إلى المولد المدمج. يُستدعى فقط إذا لم يحتوِ الردّ أي وسم محتوى.
    """
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = text.split("\n")
    out: list[str] = []
    open_list: str | None = None

    def close_list() -> None:
        nonlocal open_list
        if open_list:
            out.append(f"</{open_list}>")
            open_list = None

    def inline(value: str) -> str:
        value = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", value)
        value = re.sub(r"__(.+?)__", r"<b>\1</b>", value)
        value = re.sub(r"(?<!\*)\*(?!\s)(.+?)(?<!\s)\*(?!\*)", r"<i>\1</i>", value)
        value = re.sub(r"`([^`]+)`", r"\1", value)
        return value.strip()

    for raw_line in lines:
        line = raw_line.rstrip()
        stripped = line.strip()
        if not stripped:
            close_list()
            continue
        m = re.match(r"^(#{1,6})\s+(.*)$", stripped)
        if m:
            close_list()
            level = min(len(m.group(1)) + 1, 6)  # # → h2 (لأن h1 للعنوان)
            out.append(f"<h{level}>{inline(m.group(2))}</h{level}>")
            continue
        m = re.match(r"^[-*•]\s+(.*)$", stripped)
        if m:
            if open_list != "ul":
                close_list()
                out.append("<ul>")
                open_list = "ul"
            out.append(f"<li>{inline(m.group(1))}</li>")
            continue
        m = re.match(r"^\d+[.)]\s+(.*)$", stripped)
        if m:
            if open_list != "ol":
                close_list()
                out.append("<ol>")
                open_list = "ol"
            out.append(f"<li>{inline(m.group(1))}</li>")
            continue
        close_list()
        out.append(f"<p>{inline(stripped)}</p>")
    close_list()
    return "\n".join(out)


def _repair_truncated_html(text: str) -> str:
    """إصلاح المحتوى المقطوع (حدّ الرموز): إزالة وسم ناقص وإغلاق الوسوم المفتوحة"""
    if not text:
        return text

    # 1) وسم مفتوح لم يُغلق: <p style=... بدون > → نحذف آخر '<' وما بعدها
    last_lt = text.rfind("<")
    if last_lt != -1 and ">" not in text[last_lt:]:
        text = text[:last_lt]

    # 2) إذا انتهى النص داخل وسم/حاوية مفتوحة، نغلقها
    for tag in ("p", "li", "div", "section", "article"):
        opened = len(re.findall(rf"<{tag}\b", text, re.IGNORECASE))
        closed = len(re.findall(rf"</{tag}\s*>", text, re.IGNORECASE))
        if opened > closed:
            text = text.rstrip() + (f"</{tag}>" * (opened - closed))
    return text


def _clean_llm_html(raw: str) -> str:
    """تنظيف ردّ الذكاء الاصطناعي ليصبح HTML نظيفاً جاهزاً للعرض"""
    if not raw:
        return ""
    text = raw.strip()

    # 1) كتلة مسوّرة ```html ... ``` (أكثر ما يفعله النماذج المجانية)
    m = re.search(r"```(?:html|HTML|markdown|md)?\s*(.*?)```", text, re.DOTALL)
    if m:
        text = m.group(1).strip()
    else:
        text = re.sub(r"^```(?:html|HTML|markdown|md)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```\s*$", "", text)

    # 1.b) ردّ Markdown خالص (بدون أي وسم HTML) → نحوّله إلى HTML بدل رفضه
    if not _CONTENT_TAG_RE.search(text):
        looks_like_md = bool(re.search(r"^\s{0,3}(#{1,6}\s+|[-*•]\s+|\d+[.)]\s+)", text, re.MULTILINE))
        if looks_like_md:
            text = _markdown_to_html(text)

    # 2) إزالة أغلفة المستند الكاملة
    text = re.sub(r"<!DOCTYPE[^>]*>", "", text, flags=re.IGNORECASE)
    text = re.sub(r"<head\b.*?</head>", "", text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"</?html[^>]*>", "", text, flags=re.IGNORECASE)
    text = re.sub(r"</?body[^>]*>", "", text, flags=re.IGNORECASE)

    # 3) إسقاط أي كلام قبل أول وسم محتوى (عربي/صيني/إنجليزي...)
    m = _CONTENT_TAG_RE.search(text)
    if m and m.start() > 0:
        text = text[m.start():]

    # 4) إسقاط أي كلام بعد آخر وسم إغلاق
    last_close = text.rfind(">")
    if last_close != -1 and last_close < len(text) - 1:
        tail = text[last_close + 1:].strip()
        if tail and "<" not in tail:
            text = text[:last_close + 1]

    return _repair_truncated_html(_sanitize_html(text)).strip()


# ===== توليد الدليل الكامل (المنهجية الموحدة) =====

_GUIDE_METHODOLOGY = """أنت أستاذ متخصص في التكوين المهني الجزائري، ولديك خبرة طويلة في إعداد أدلة المتربصين.

أنتِج دليل متربص متكامل وفق المنهجية الموحدة التالية بالضبط:

## الهيكل العام:

### 1. المقدمة
<h2>المقدمة</h2>
<p>مقدمة تشرح أهمية الموضوع في مجال {spec} وتعرض أهداف الوحدة التدريبية.</p>

### 2. ثمانية فصول
لكل فصل:
- عنوان الفصل (الفصل الأول، الفصل الثاني، ...)
- محتوى الفصل (شرح مفاهيمي)
- 4 أوراق تدريب (ورقة تدريب 01 إلى 04)
- 2 حالات تطبيقية (حالة تطبيقية 01 إلى 02)

### 3. بطاقات المهارات المهنية
5-6 بطاقات مهارية

### 4. حلول أوراق التدريب والحالات

## تركيب كل ورقة تدريب (بالضبط):
<div class="worksheet">
<h3>ورقة تدريب XX — عنوان</h3>
<p><b>الفصل:</b> الفصل الأول | <b>العمل:</b> فردي أو ثنائي | <b>الوسائل:</b> ذكر الوسائل</p>
<p><b>الوضعية:</b> وصف الوضعية المهنية الافتراضية</p>
<p><b>المطلوب:</b> وصف المهام المطلوبة</p>
<p><b>منهج الإنجاز:</b> خطوات الإنجاز المهنية</p>
<p><b>فحص الأداء:</b> نقاط الفحص والتقييم</p>
<p><b>مساحة العمل والتبرير:</b></p>
<p class="work-space">.....................................................................</p>
<p><b>تقييم ذاتي:</b> معايير التقييم الذاتي</p>
</div>

## تركيب كل حالة تطبيقية (بالضبط):
<div class="case">
<h3>حالة تطبيقية XX — عنوان</h3>
<p><b>وضعية مهنية افتراضية:</b> وصف الوضعية</p>
<p><b>العمل المطلوب:</b> وصف المهام</p>
<p><b>المسار المهني:</b> المسار والصلاحيات</p>
<p><b>الدليل المطلوب:</b> الأدلة المطلوبة</p>
<p><b>تسجيل الخطوات والنتيجة:</b></p>
<p class="work-space">.....................................................................</p>
<p><b>التحقق:</b> كيفية التحقق والمتابعة</p>
</div>

## تركيب كل بطاقة مهارية (بالضبط):
<div class="skill-card">
<h3>بطاقة مهارية XX — عنوان</h3>
<p><b>السياق:</b> وصف السياق</p>
<p><b>المدخلات والوسائل:</b> ذكر المدخلات والوسائل</p>
<p><b>خطوات الإنجاز:</b> وصف الخطوات</p>
<p><b>معايير الإتقان:</b> ذكر المعايير</p>
<p><b>أدلة الممارسة:</b> الأدلة المطلوبة</p>
<p><b>تقدير الأداء:</b> مستويات التقدير</p>
<p><b>الملاحظات:</b></p>
<p class="work-space">.....................................................................</p>
</div>

## تركيب الحلول:
<h2>حلول أوراق التدريب والحالات</h2>
لكل فصل: <h3>حلول الفصل X</h3> ثم حلول الأوراق والحالات

## متطلبات المحتوى (إلزامية):
- اللغة: العربية الفصحى الواضحة والمبسطة، مع المصطلح المهني بالفرنسية بين قوسين عند أول ذِكر (مثال: ضبط المحرك (réglage moteur)). ممنوع أي كلمة أجنبية أخرى (سيريلية/صينية) أو خلط لغات.
- العمق: مناسب لمستوى متربص في التكوين المهني الجزائري (شهادة الكفاءة المهنية / شهادة التخصص المهني).
- التخصص: كل المحتوى مرتبط حصراً بـ «{subject}» في مجال «{spec}» — ممنوع الكلام العام أو الحشو.
- لكل فصل: شرح مفاهيمي لا يقلّ عن 100 كلمة + ورقة تدريب واحدة على الأقل + حالة تطبيقية واحدة على الأقل، بمحتوى حقيقي مفصّل (وضعيات ووسائل وأدوات حقيقية من الورشة).
- في المجموع على الدليل كله: 8 فصول كاملة (كلها بعنوان <h2>) + 4 أوراق تدريب على الأقل + حالتان تطبيقيتان على الأقل + 3 بطاقات مهارية على الأقل + قسم «حلول أوراق التدريب والحالات».
- **الأهم: أكمِل كل الأقسام الثمانية من البداية إلى النهاية ولا تتوقّف في المنتصف**؛ إن ضاقت المساحة فاختصر داخل كل قسم ولا تحذف أي قسم.
- المحتوى التقني يجب أن يكون صحيحاً ودقيقاً: أسماء الأدوات، خطوات الإنجاز، معايير الضبط، درجات الربط، احتياطات السلامة.
- ممنوع منعاً باتاً: عبارات الحشو مثل «…» أو «إلخ» أو «(يُذكر هنا)» أو «هدف 1/مفهوم 2» أو «العنوان»، وممنوع تكرار نفس الفقرة أو نفس المثال.
- التنسيق: HTML فقط بالعناصر المحددة أعلاه بالضبط (h2/h3/p/ul/ol/b/div)، بلا Markdown وبلا سمات style أو class غير المذكورة، وبلا <script> أو <style> أو <iframe>.
- لا تضيف أي نص خارج الهيكل المحدد (لا مقدمة عنك ولا خاتمة).

ابدأ الرد مباشرة بـ <h2>المقدمة</h2> وانتهِ بآخر وسم إغلاق. ممنوع منعاً باتاً: أسوار ``` أو ```html، أو <!DOCTYPE>، أو <html>/<head>/<body>، أو أي كلام/شرح قبل المحتوى أو بعده.

أرجع محتوى HTML الكامل للدليل فقط، بدون أي نص خارجي."""


def _title_from_content(content: str, fallback: str) -> str:
    """استخراج العنوان من المحتوى: <h1> أولاً، ثم أول <h2> غير عام (ليس «المقدمة»)"""
    content = content or ""
    m = re.search(r"<h1[^>]*>(.*?)</h1>", content, re.DOTALL | re.IGNORECASE)
    if m:
        t = re.sub(r"<[^>]+>", "", m.group(1)).strip()
        if t:
            return _extract_title(t)
    for m in re.finditer(r"<h2[^>]*>(.*?)</h2>", content, re.DOTALL | re.IGNORECASE):
        t = re.sub(r"<[^>]+>", "", m.group(1)).strip()
        if not t or t in _GENERIC_TITLES or len(t) <= 3:
            continue
        if _CHAPTER_TITLE_RE.match(t):  # «الفصل الأول» ليس عنوان الدليل
            continue
        return _extract_title(t)
    return fallback


def generate_guide_full(spec: str, subject: str):
    """
    توليد دليل متربص كامل وفق المنهجية الموحدة.
    نداء واحد فقط (مهم لحدّ الأداة المجانية: ردّ كل 45 ثانية).
    يُرجع (العنوان, المحتوى HTML الكامل)
    """
    prompt = _GUIDE_METHODOLOGY.format(spec=spec, subject=subject)
    content = _clean_llm_html(_call_llm(prompt, temperature=0.7, max_tokens=8000))
    title = _title_from_content(content, f"دليل المتربص في {subject} — {spec}")
    return title, content


# ===== توليد الدرس (مختصر — بدون المنهجية الموحدة) =====

def generate_lesson_simple(spec: str, subject: str):
    """توليد درس كامل (نداء واحد) — أهداف، مفاهيم، شرح، تطبيقات، تمرين، خلاصة"""
    content = _call_llm(
        f"""أنت أستاذ خبير في التكوين المهني الجزائري. أنتِج درساً تعليمياً كاملاً ومفصّلاً حول «{subject}» ضمن تخصص «{spec}»، موجّهاً لمتربص في التكوين المهني، بالعربية الفصحى المبسطة مع المصطلح المهني بالفرنسية عند أول ذِكر.

الهيكل المطلوب بالضبط (HTML فقط، بهذا الترتيب، وبكل الأقسام إلزامياً):

<h2>درس: {subject}</h2>
<h3>الأهداف التعلّمية</h3>
<ul><li>4 أهداف سلوكية قابلة للقياس، تبدأ كلها بـ «أن يكون المتربص قادراً على…»</li></ul>
<h3>المفاهيم الأساسية</h3>
<ul><li>5 إلى 7 مفاهيم تقنية مع تعريف موجز ودقيق لكل مفهوم (المصطلح بالعربية والفرنسية)</li></ul>
<h3>الشرح التفصيلي</h3>
<p>3 إلى 4 فقرات مفصّلة (لا تقلّ عن 150 كلمة إجمالاً) تشرح المبدأ التقني، المكوّنات، طريقة العمل، والعلاقة بينها، بأسلوب مهني دقيق.</p>
<h3>التطبيقات العملية</h3>
<ol><li>3 تطبيقات مهنية واقعية من الورشة/المصلحة، لكل تطبيق: الهدف، الأدوات والوسائل، وخطوات الإنجاز المرقّمة.</li></ol>
<h3>الأخطاء الشائعة واحتياطات السلامة</h3>
<ul><li>3 أخطاء يقع فيها المتربص عادةً + كيفية تفاديها</li><li>قواعد السلامة والصحة المهنية الخاصة بهذا الموضوع ومعدات الوقاية اللازمة</li></ul>
<h3>تمرين تطبيقي</h3>
<p><b>الوضعية:</b> وضعية مهنية قصيرة وواقعية. <b>المطلوب:</b> المهام المطلوبة بدقّة. <b>معايير التقييم:</b> 3 معايير واضحة.</p>
<h3>الخلاصة</h3>
<p>ملخّص من 3 أسطر يربط المفاهيم بالتطبيق العملي.</p>
<h3>تقييم ذاتي</h3>
<ul><li>4 عبارات تقييم ذاتي يبدأ كل منها بـ «أستطيع أن…»</li></ul>

قواعد الجودة الإلزامية:
- المحتوى يجب أن يكون حقيقياً ومحدّداً ومرتبطاً بـ «{subject}» في «{spec}» — ممنوع الحشو أو العموميات.
- أسماء الأدوات، خطوات العمل، والأرقام/المعايير يجب أن تكون صحيحة تقنياً.
- ممنوع منعاً باتاً: عبارات مثل «هدف 1», «مفهوم 1», «…», «إلخ», «(يُذكر هنا)», أو تكرار نفس الفقرة/المثال.
- ابدأ الرد مباشرة بـ <h2> ولا تكتب أسوار ``` ولا Markdown ولا أي كلام قبل المحتوى أو بعده، ولا تستعمل <script>/<style>/<iframe>.""",
        temperature=0.7, max_tokens=3000
    )
    content = _clean_llm_html(content)
    title = _title_from_content(content, f"درس {subject} — {spec}")
    return title, content


# ===== استخراج التخصص والمواد =====

def extract_specialization_and_subjects(text: str):
    """استخراج التخصص والمواد من نص برنامج التكوين المهني"""
    prompt = f"""أنت مساعد متخصص في برامج التكوين المهني الجزائرية.

قم بتحليل النص المستخرج من برنامج تكوين مهني واستخراج:

1. اسم التخصص بالصيغة الكاملة (مثال: "ميكانيك إصلاح المركبات الخفيفة • 0709MME • شهادة الكفاءة المهنية")
2. جميع المواد مع رموزها وأسماءها:
   - MQ = Module Qualifiant (الوحدة المهنية التخصصية)
   - MC = Module Commun (الوحدة المشتركة)
   - قم بترجمة أسماء المواد إلى العربية إذا كانت بالفرنسية

أرجع النتيجة كصيغة JSON فقط (بدون أي نص آخر):

{{
    "specialization": "التخصص الكامل بالصيغة المذكورة",
    "subjects": [
        {{"code": "MQ1", "name": "الاسم بالعربية", "original_name": "nom original"}},
        {{"code": "MC1", "name": "الاسم بالعربية", "original_name": "nom original"}},
        ...
    ]
}}

إذا لم تجد التخصص، ضع "غير معروف".
إذا لم تجد المواد، ضع قائمة فارغة.

---
نص البرنامج:
{text[:8000]}"""

    result = _call_llm(prompt, temperature=0.3)
    json_match = re.search(r'\{.*\}', result, re.DOTALL)
    if json_match:
        try:
            return json.loads(json_match.group())
        except json.JSONDecodeError:
            pass

    return {"specialization": "غير معروف", "subjects": []}


def is_available() -> bool:
    """هل يوجد مزوّد AI حقيقي (Gemini أو الأداة المجانية)؟"""
    return active_provider() != "builtin"


def check_connection() -> dict:
    """فحص حقيقي لأول مزوّد متاح (Gemini إن وُجد مفتاح، وإلا الأداة المجانية)"""
    from . import ai_free
    if api_key():
        try:
            reply = _call_gemini("أجب بكلمة واحدة فقط: تم", temperature=0.0, max_tokens=64)
            return {"ok": True, "provider": "gemini", "model": model_name(), "reply": reply[:50]}
        except Exception as e:
            gem_err = str(e)[:200]
            if not ai_free.enabled():
                return {"ok": False, "provider": "gemini", "model": model_name(), "error": gem_err}
            res = ai_free.check()
            res["gemini_error"] = gem_err
            return res
    if ai_free.enabled():
        res = ai_free.check()
        res["provider"] = "free"
        return res
    return {"ok": False, "provider": "builtin",
            "error": "لا مفتاح Gemini ولا أداة مجانية — سيُستعمل المولد المدمج فقط"}
