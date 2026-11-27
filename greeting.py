"""تحيّات الدفتر. قواعدها: بلا مذكّر ولا مؤنّث (لا نعرف)، بلا لوم على الغياب، جملتان على الأكثر."""
import datetime as _dt

_DAYS = ["الإثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]
# أسماء الأشهر الميلادية كما تُكتب في الجزائر
_MONTHS = ["جانفي", "فيفري", "مارس", "أفريل", "ماي", "جوان", "جويلية", "أوت",
           "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]

# السياق: (بداية التحية، السطر الثاني)
_TEXT = {
    "morning": ("صباح النور", "صفحة جديدة وقلم جاهز."),
    "afternoon": ("أهلًا بعودتك", "ماذا نتعلّم اليوم؟"),
    "evening": ("مساء الخير", "نراجع ما تبقّى من اليوم؟"),
    "night": ("الليل هادئ", "ونَفَسٌ عميق قبل أن نكمل."),
    "absence": ("اشتقنا إليك", "الصفحة كما تركتها."),
    "friday": ("جمعة مباركة", "اليوم بلا عجلة."),
    "exam": ("بالتوفيق", "نحن معك."),
}


def arabic_date(now=None):
    now = now or _dt.datetime.now()
    return "%s %d %s %d" % (_DAYS[now.weekday()], now.day, _MONTHS[now.month - 1], now.year)


def _head(base, name):
    # الاسم كما كتبه التلميذ تمامًا (لا نقسمه: «عبد الرحمن» ليس «عبد»)
    return "%s يا %s." % (base, name) if name else base + "."


def first(name):
    """أول صفحة بعد الغلاف."""
    return ("أهلًا يا %s." % name if name else "أهلًا بك."), "هذه أول صفحة في دفترك."


def exam_active(catalog, today):
    """أسبوع الامتحان من الفهرس: "exam_week": {"from": "2027-05-30", "to": "2027-06-10"}."""
    try:
        ex = (catalog or {}).get("exam_week") or {}
        return _dt.date.fromisoformat(ex["from"]) <= today <= _dt.date.fromisoformat(ex["to"])
    except Exception:
        return False


def pick(name, now=None, last_open=None, exam=False):
    """يختار تحية اليوم: (العنوان، السطر الثاني)."""
    now = now or _dt.datetime.now()
    absent = False
    try:
        absent = (now.date() - _dt.date.fromisoformat(last_open)).days >= 7
    except Exception:
        pass
    if exam:
        key = "exam"
    elif absent:
        key = "absence"
    elif now.weekday() == 4:  # الجمعة
        key = "friday"
    elif now.hour < 5:
        key = "night"
    elif now.hour < 12:
        key = "morning"
    elif now.hour < 18:
        key = "afternoon"
    else:
        key = "evening"
    base, sub = _TEXT[key]
    return _head(base, name), sub
