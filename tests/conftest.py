"""
حارس الاختبارات: يمنع pytest من الاتّصال بقاعدة بيانات الإنتاج (Neon).

`app/main.py` يستدعي `load_dotenv()` الذي يقرأ ملف `.env` المحلي، وقد يحتوي
`DATABASE_URL` الحقيقي. نضع هنا قيمة فارغة (غير قابلة للاستبدال من `.env`)
حتى تعمل الاختبارات دائماً على SQLite مؤقّتة.
"""
import os
import tempfile

# مهم: يُنفَّذ قبل استيراد أي وحدة من التطبيق (pytest يحمّل conftest أولاً)
os.environ["DATABASE_URL"] = ""  # قيمة موجودة لكن فارغة → لا يستبدلها load_dotenv
os.environ.setdefault("DALILI_DATA_DIR", tempfile.mkdtemp(prefix="dalili-test-"))
os.environ["FREE_AI_ENABLED"] = "0"
os.environ.pop("GITHUB_TOKEN", None)
# الرموز الرئيسية: قيم فارغة (موجودة) حتى لا تتسرّب قيم `.env` المحلي إلى الاختبارات
for _key in ("MASTER_PASSCODE", "INITIAL_PASSCODE", "OWNER_PASSCODE"):
    os.environ[_key] = ""
