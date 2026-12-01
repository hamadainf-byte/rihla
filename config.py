"""إعدادات المشروع: عدّل هذه القيم فقط."""
import os

APP_NAME = "LearniO"
APP_VERSION = "0.7.7"   # ارفعه عند كل إصدار جديد (ويجب أن يطابق version في pyproject.toml)

# ---------- تحديث التطبيق ----------
# الإصدارات تُنشر آليًا في مستودع rihla-data العام (Releases) عند كل بناء ناجح.
UPDATE_REPO = "hamadainf-byte/rihla-data"
# فحص الإصدار يبدأ من GitHub Pages (نفس مصدر catalog.json المعروف أنه يصل لهاتفك)، ثم من Releases احتياطيًا.
# (روابط Releases تمر عبر release-assets.githubusercontent.com وقد يحجبه بعض مزودي الإنترنت)
UPDATE_INFO_URL = "https://hamadainf-byte.github.io/rihla-data/version.json"
UPDATE_INFO_URL_FALLBACK = "https://github.com/%s/releases/latest/download/version.json" % UPDATE_REPO
# {abi} يُستبدل بمعمارية هاتف المستخدم: arm64-v8a أو armeabi-v7a أو x86_64
UPDATE_APK_URL = "https://github.com/%s/releases/latest/download/rihla-taallum-{abi}.apk" % UPDATE_REPO

# ما يفتحه الضغط على بطاقة «أقل من 5 سنوات» (رابط). اتركه فارغًا: تقفز البطاقة فقط، ولا يُفتح شيء.
KIDS_URL = ""

# عارض الملفات: أقصى حجم لملف PDF يُجلب داخل التطبيق (ميغابايت)
PDF_MAX_MB = 40

# رابط ملف الفهرس على GitHub Pages (اتركه فارغًا لاستعمال الفهرس المدمج).
CATALOG_URL = "https://hamadainf-byte.github.io/rihla-data/catalog.json"

# يعرض سطرًا صغيرًا في شاشة المواد يبيّن مصدر المحتوى (اجعله False بعد أن تتأكد)
SHOW_SOURCE = False

# رقم واتساب المعلم بالصيغة الدولية، بدون + وبدون مسافات.
# اتركه فارغًا فيتعطل زر "اسأل المعلم".
TEACHER_WHATSAPP = "213774411429"

# يعرض سطرًا صغيرًا أسفل شاشة المواد يبيّن مصدر الفهرس (اجعله False عند الإصدار)
DEBUG = False

# تشخيص زر الرجوع في أندرويد: يعرض رسالة صغيرة عند كل ضغطة ويكشف سبب أي فشل. اجعله False بعد أن يعمل.
DEBUG_BACK = False

# المراحل بالترتيب الذي تظهر به، ولكل صف رمز يُستعمل في الفهرس (مثل m4 و s3)
STAGES = [
    ("primary", "ابتدائي", [
        ("p1", "الأولى ابتدائي"),
        ("p2", "الثانية ابتدائي"),
        ("p3", "الثالثة ابتدائي"),
        ("p4", "الرابعة ابتدائي"),
        ("p5", "الخامسة ابتدائي"),
    ]),
    ("middle", "متوسط", [
        ("m1", "الأولى متوسط"),
        ("m2", "الثانية متوسط"),
        ("m3", "الثالثة متوسط"),
        ("m4", "الرابعة متوسط"),
    ]),
    ("secondary", "ثانوي", [
        ("s1", "الأولى ثانوي"),
        ("s2", "الثانية ثانوي"),
        ("s3", "الثالثة ثانوي"),
    ]),
]

# رمز الصف ← اسمه
YEARS = {yid: name for _, _, ys in STAGES for yid, name in ys}


def stage_of(year_id):
    """مرحلة الصف المحفوظ (أو None)."""
    for key, _, ys in STAGES:
        if any(yid == year_id for yid, _ in ys):
            return key
    return None


# رابط صفحتك على فيسبوك (اتركه فارغًا لإخفاء الأيقونة)
FACEBOOK_URL = "https://www.facebook.com/share/1FZ1Q5FDpw/"

# أسماء المواد (المفتاح هو رمز المجلد في المستودع)
SUBJECT_NAMES = {
    "arabic": "عربية",
    "math": "رياضيات",
    "french": "فرنسية",
    "english": "إنجليزية",
    "islamic": "تربية إسلامية",
    "civics": "تربية مدنية",
    "science": "تربية علمية وتكنولوجيا",
    "hist_geo": "تاريخ وجغرافيا",
    "svt": "علوم الطبيعة والحياة",
    "physics_tech": "علوم فيزيائية وتكنولوجية",   # المتوسط والأولى ثانوي
    "physics": "علوم فيزيائية",                     # الثانية والثالثة ثانوي
    "philosophy": "فلسفة",
    "islamic_sci": "علوم إسلامية",
    "computer": "إعلام آلي",
}

_PRIMARY_12 = ["arabic", "math", "islamic", "civics", "science"]
_PRIMARY_3 = _PRIMARY_12 + ["french"]
_PRIMARY_45 = _PRIMARY_3 + ["hist_geo"]
_MIDDLE = ["arabic", "math", "french", "english", "hist_geo", "svt", "physics_tech", "islamic", "civics"]
_SECONDARY_1 = _MIDDLE + ["computer"]
_SECONDARY_23 = ["math", "physics", "svt", "arabic", "french", "english", "hist_geo", "philosophy", "islamic_sci"]

# مواد كل صف بالترتيب الذي تظهر به
SUBJECTS_BY_YEAR = {
    "p1": _PRIMARY_12,
    "p2": _PRIMARY_12,
    "p3": _PRIMARY_3,
    "p4": _PRIMARY_45,
    "p5": _PRIMARY_45,
    "m1": _MIDDLE, "m2": _MIDDLE, "m3": _MIDDLE, "m4": _MIDDLE,
    "s1": _SECONDARY_1,
    "s2": _SECONDARY_23,
    "s3": _SECONDARY_23,
}

# وسم الشعبة بين قوسين بجانب "اختر المادة" في الثانوي
TRACK_LABELS = {
    "s1": "علوم وتكنولوجيا",
    "s2": "علوم تجريبية",
    "s3": "علوم تجريبية",
}


def subjects_for(year_id):
    """قائمة (رمز المادة، اسمها) للصف المحدد."""
    return [(sid, SUBJECT_NAMES[sid]) for sid in SUBJECTS_BY_YEAR.get(year_id, [])]


# أزرار الامتحانات: (مفتاح، العنوان، من سنة، إلى سنة)
EXAM_RANGES = [
    ("r2020", "2020 - 2026", 2020, 9999),
    ("r2010", "2010 - 2019", 2010, 2019),
    ("before", "قبل 2010", 0, 2009),
]

# ---------- ثيم الكرّاس ----------
BLUE = "#1F3FA8"      # حبر الدفتر
INK = "#14213D"       # نص داكن
MUTED = "#4A5470"     # قلم الرصاص
BG = "#FAF6EA"        # ورق الدفتر
LINE = "#C9D3E8"
SOFT = "#E8F0FF"
ORANGE = "#F29E4C"
CARD = "#FFFDF6"      # بطاقة ورقية
RED = "#D9534F"       # هامش الدفتر وخطوط التسطير (زينة فقط)
RED_TEXT = "#C0392B"  # حبر المعلّم الأحمر للنص
RIBBON = "#B3261E"
STICKY = "#FFF1A8"    # الورقة اللاصقة
MARK = "#FFE45C"      # قلم التظليل الفسفوري

# لون شريط كل مادة (مثل فواصل الدفتر)
SUBJECT_COLORS = {
    "arabic": "#B0413E", "math": "#1F3FA8", "islamic": "#2E7D5B", "civics": "#C77B00",
    "science": "#6A3FB5", "french": "#C2185B", "english": "#00838F", "hist_geo": "#8D6E3F",
    "svt": "#388E3C", "physics_tech": "#1565C0", "physics": "#1565C0",
    "philosophy": "#5D4037", "islamic_sci": "#2E7D5B", "computer": "#455A64",
}

# خط اليد للعناوين: نزّل Aref Ruqaa (Bold) من Google Fonts وضعه في assets/fonts باسم ArefRuqaa-Bold.ttf
# إن لم يوجد الملف يعمل التطبيق بالخط العادي دون أي خطأ.
_HAND = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "fonts", "ArefRuqaa-Bold.ttf")
HAND_FONT = "ArefRuqaa" if os.path.exists(_HAND) else None

# ---------- غلاف الدفتر (اسم التلميذ ولون غلافه) ----------
GOLD = "#F2C55C"
GOLD_DARK = "#E3AE3B"
# (اللون، الوصف). الأول هو الافتراضي، وهو الأقرب لشريط الإشارة الأحمر الحالي.
COVER_COLORS = [
    ("#9B2335", "غلاف أحمر"),
    ("#1B3A8C", "غلاف أزرق"),
    ("#1E6B4B", "غلاف أخضر"),
    ("#5B3A8C", "غلاف بنفسجي"),
    ("#0F6B73", "غلاف أخضر مزرق"),
]
