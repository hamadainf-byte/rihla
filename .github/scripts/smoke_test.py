#!/usr/bin/env python3
"""اختبار الدخان: يشغّل كل شاشات التطبيق بمكتبة flet «وهمية» ويكتشف أخطاء التشغيل قبل البناء.

الاستعمال من جذر المشروع (لا يحتاج flet ولا إنترنت):
    python .github/scripts/smoke_test.py

ماذا يفعل؟
  1) يستورد كل الوحدات (يلتقط ModuleNotFoundError وNameError وأخطاء الاستيراد).
  2) يشغّل شاشة البداية بساعة وهمية حتى زر «ابدأ».
  3) يتجوّل في التطبيق كمستخدم: يضغط كل زر وكل بطاقة، ويكتب كلمات في البحث، في كل الصفوف.
  4) يتحقق أن كل صورة/صوت تُطلب موجودة في assets، وأن الروابط المفتوحة سليمة.

حدوده: لا يتحقق من أن Flet الحقيقي يقبل كل معامل (هذا يكشفه: flet run main.py)،
ولا من مظهر الشاشة. لكنه يكشف أخطاء المنطق والأسماء والتنقل.
"""
import asyncio
import hashlib
import inspect
import json
import os
import sys
import tempfile
import time
import traceback
import types
from pathlib import Path


# على Windows (خصوصًا بإعدادات فرنسية) يكون ترميز المخرجات المحوَّلة (Tee-Object أو >) قديمًا ولا يعرف العربية
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ["FLET_APP_STORAGE_DATA"] = tempfile.mkdtemp(prefix="rihla_smoke_")

SRC_REQUESTS = set()      # كل src/image_src يُطلب من assets
PRINT_CALLS, SAVE_CALLS = [], []   # استدعاءات الطباعة والحفظ الوهمية
ALL_TEXT = set()                   # كل النصوص التي ظهرت في أي شاشة
LAUNCHED = []                      # روابط فُتحت عبر UrlLauncher الحقيقي في app.open_url
VIEWER_OPENS = []                  # (العنوان، الرابط) كلما فُتح العارض
FAILURES = []             # (مسار الوصول، الخطأ)
OPENED_URLS = []


# ======================================================================
# flet وهمية: أي اسم يصير فئة تقبل أي معاملات وتحتفظ بها كخصائص
# ======================================================================
class _Meta(type):
    def __getattr__(cls, name):
        if name.startswith("__"):
            raise AttributeError(name)
        sub = _Meta(name, (_Base,), {})
        setattr(cls, name, sub)
        return sub


class _Base(metaclass=_Meta):
    def __init__(self, *args, **kw):
        self._args = args
        self.__dict__.update(kw)
        for key in ("src", "image_src"):
            if isinstance(kw.get(key), str):
                SRC_REQUESTS.add(kw[key])

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return None


def _install_stub():
    ft = types.ModuleType("flet")
    cache = {}

    def getter(name):
        if name.startswith("__"):
            raise AttributeError(name)
        if name not in cache:
            cache[name] = _Meta(name, (_Base,), {})
        return cache[name]

    ft.__getattr__ = getter
    sys.modules["flet"] = ft

    fta = types.ModuleType("flet_audio")

    class Audio(_Base):
        async def play(self):
            return None

        async def release(self):
            return None

    fta.Audio = Audio
    sys.modules["flet_audio"] = fta

    # FilePicker وهمي يسجّل ما يُحفَظ (يتحقق أن src_bytes وfile_name يصلان)
    class FilePicker(_Base):
        async def save_file(self, **kw):
            SAVE_CALLS.append(kw)
            return "/storage/emulated/0/Download/" + str(kw.get("file_name"))

    cache["FilePicker"] = FilePicker

    class UrlLauncher(_Base):
        fail = False

        async def launch_url(self, url, **kw):
            if UrlLauncher.fail:
                raise RuntimeError("no browser")
            LAUNCHED.append(url)

    cache["UrlLauncher"] = UrlLauncher

    # flet_printing وهمي: Printing.print_pdf وPdfPreview
    fp = types.ModuleType("flet_printing")

    class Printing(_Base):
        async def print_pdf(self, pdf, name="document"):
            PRINT_CALLS.append((bytes(pdf), name))
            return True

    class PdfPreview(_Base):
        pass

    fp.Printing, fp.PdfPreview = Printing, PdfPreview
    sys.modules["flet_printing"] = fp


# ======================================================================
# صفحة وهمية
# ======================================================================
class _Stop(BaseException):
    """يقطع حلقة «الجاهزية» الأبدية في شاشة البداية (BaseException كي لا يلتقطها except Exception)."""


class FakePage:
    def __init__(self):
        self.views = [_Base()]
        self.controls = []
        self.services = []
        self.width = 390
        self.web = False
        self.threads = []
        self.updates = 0
        self.update_hook = None

    def update(self):
        self.updates += 1
        if self.update_hook:
            self.update_hook()

    def clean(self):
        self.controls.clear()

    def add(self, *c):
        self.controls.extend(c)

    def run_task(self, fn, *a):
        r = fn(*a)
        if inspect.iscoroutine(r):
            asyncio.run(r) if not _loop_running() else r.close()

    def run_thread(self, fn):
        self.threads.append(fn)

    def show_dialog(self, d):
        pass


def _loop_running():
    try:
        asyncio.get_running_loop()
        return True
    except RuntimeError:
        return False


# ======================================================================
# أدوات التجوّل في شجرة العناصر
# ======================================================================
def _flatten(v):
    if isinstance(v, _Base):
        yield v
    elif isinstance(v, (list, tuple)):
        for x in v:
            yield from _flatten(x)
    elif isinstance(v, dict):
        for x in v.values():
            yield from _flatten(x)


def children(node):
    """كل العناصر الأبناء: من الخصائص ومن المعاملات الموضعية، بما فيها القوائم المتداخلة."""
    out = []
    for v in list(vars(node).values()):
        out.extend(_flatten(v))
    return out


def walk(node):
    seen, stack = set(), [node]
    while stack:
        n = stack.pop()
        if id(n) in seen:
            continue
        seen.add(id(n))
        yield n
        stack.extend(children(n))


def all_text(node):
    parts = []
    for n in walk(node):
        if type(n).__name__ == "Text":
            if n._args and isinstance(n._args[0], str):
                parts.append(n._args[0])
            elif isinstance(vars(n).get("value"), str) and vars(n)["value"]:
                parts.append(vars(n)["value"])  # ft.Text(value=...)
            for sp in (getattr(n, "spans", None) or []):
                t = getattr(sp, "text", None)
                if isinstance(t, str):
                    parts.append(t)
    return parts


def fingerprint(screen):
    return hashlib.md5("|".join(all_text(screen)).encode("utf-8")).hexdigest()


def clickables(screen):
    """(وصف، دالة) لكل معالج ضغط في الشاشة."""
    found = []
    for n in walk(screen):
        h = vars(n).get("on_click")
        if callable(h):
            label = " ".join(all_text(n))[:40] or type(n).__name__
            found.append((label, h))
    return found


def ft_container():
    return sys.modules["flet"].Container()


def call(handler, ev):
    """يستدعي المعالج بالمعاملات التي يقبلها توقيعه فعلًا (e أو بلا معاملات)، فتظهر أخطاؤه الحقيقية."""
    try:
        inspect.signature(handler).bind(ev)
        return handler(ev)
    except TypeError as bind_err:
        if "too many positional" in str(bind_err) or "takes 0 positional" in str(bind_err):
            return handler()
        raise


def textfields(screen):
    return [n for n in walk(screen) if type(n).__name__ == "TextField" and callable(vars(n).get("on_change"))]


# ======================================================================
# فهرس تجريبي غني
# ======================================================================
def sample_catalog():
    lessons = [
        {"title": "المتتاليات العددية", "video": "https://www.youtube.com/watch?v=abc"},
        {"title": "الدوال الأسّيّة", "url": "content/middle/m4/math/lessons/l2.pdf"},
        {"title": "درس بلا رابط"},
    ]
    summaries = [
        {"title": "ملخص المتتاليات", "url": "content/middle/m4/math/summaries/s1.pdf"},
        {"title": "ملخص الإحصاء", "pdf": "https://example.com/x.pdf"},
        {"title": "ملخص بلا رابط"},
    ]
    exams = [
        {"title": "بكالوريا 2025 - رياضيات", "type": "بكالوريا", "term": "2025", "url": "content/a.pdf"},
        {"title": "بكالوريا 2017 - رياضيات", "type": "بكالوريا", "url": "content/b.pdf"},
        {"title": "فرض الفصل الأول", "type": "فرض", "term": "الفصل الأول", "url": "content/c.pdf"},
        {"title": "امتحان قديم 2003", "year": 2003, "url": "content/d.pdf"},
    ]
    from config import SUBJECT_NAMES, YEARS
    years = {y: {"lessons": lessons, "summaries": summaries, "exams": exams} for y in YEARS}
    return {
        "version": 2,
        "exam_week": {"from": "2026-11-01", "to": "2026-12-31"},
        "subjects": [{"id": sid, "name": nm, "years": years} for sid, nm in SUBJECT_NAMES.items()],
        "notifications": [
            {"id": "n1", "title": "إشعار عام", "date": "2026-11-18", "body": "نص"},
            {"id": "n2", "title": "إشعار للرابعة متوسط", "date": "2026-11-19", "year": "m4",
             "target": {"subject": "math", "section": "exams", "exam_year": 2025}},
            {"id": "n3", "title": "إشعار برابط", "date": "2026-11-17", "url": "https://example.com"},
            {"id": "n4", "title": "إشعار للملخصات", "target": {"subject": "math", "section": "summaries"}},
        ],
    }


# ======================================================================
# الاختبارات
# ======================================================================
def record(path, ex):
    tb = traceback.extract_tb(ex.__traceback__)
    where = ""
    for fr in reversed(tb):
        if str(ROOT) in fr.filename and ".github" not in Path(fr.filename).parts:
            where = " @ %s:%d" % (Path(fr.filename).relative_to(ROOT).as_posix(), fr.lineno)
            break
    FAILURES.append((path, "%s: %s%s" % (type(ex).__name__, ex, where)))


def step(name, fn):
    try:
        fn()
        print("  ✅", name)
        return True
    except _Stop:
        print("  ✅", name)
        return True
    except Exception as ex:  # noqa: BLE001
        print("  ❌", name, "→", type(ex).__name__, ex)
        record(name, ex)
        return False


def main():
    _install_stub()
    print("اختبار الدخان بمكتبة flet وهمية (لا يحتاج إنترنت)\n")

    print("[1] استيراد كل الوحدات")
    mods = {}
    for name in ["config", "storage", "catalog", "greeting", "ui", "app", "main",
                 "screens", "screens.cover", "screens.intro", "screens.notifications",
                 "screens.subject_page", "screens.subjects", "screens.year"]:
        step("import " + name, lambda n=name: mods.__setitem__(n, __import__(n, fromlist=["x"])))
    if FAILURES:
        return report()

    import app as app_mod
    import catalog
    import config
    import storage
    from screens import cover, intro, notifications, subject_page, subjects, year  # noqa: F401

    cat = sample_catalog()
    catalog.fetch = lambda timeout=8: (cat, "online")  # بلا شبكة

    # الخيوط الخلفية في App.__init__ (جلب الفهرس وفحص التحديث) تُحيَّد هنا كي تبقى الاختبارات حتمية؛
    # سلوكها نفسه يُختبر منفصلًا أدناه
    orig_check_update = app_mod.App._check_update
    app_mod.App._check_update = lambda self: None
    app_mod.App._load_catalog = lambda self: self.ready.set()

    import screens.viewer as viewer_mod
    PDF_BYTES = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"
    orig_fetch_pdf = viewer_mod.fetch_pdf
    viewer_mod.fetch_pdf = lambda url, timeout=25: PDF_BYTES   # بلا شبكة داخل التجوّل
    _real_viewer_show = viewer_mod.show

    def _spy_show(app_, title, url, back):
        VIEWER_OPENS.append((title, url))
        return _real_viewer_show(app_, title, url, back)

    viewer_mod.show = _spy_show

    def new_app():
        page = FakePage()
        a = app_mod.App(page)
        a.catalog = cat
        a.shown = []
        a.opened = []
        real_show = a.show
        a.show = lambda screen, back=None: (a.shown.append((screen, back, a.year)), real_show(screen, back))[1]
        a.open_url = lambda url: a.opened.append(url)
        return a

    # ---------------------------------------------------------------- [2] بيانات pure
    print("\n[2] دوال البحث والفهرس")

    def t_search():
        n = subject_page._norm
        assert n("أَحْمَد") == n("احمد"), "تجاهل التشكيل والهمزة"
        assert n("مدرسة") == n("مدرسه"), "التاء المربوطة"
        assert n("١٢٣") == "123", "الأرقام الهندية"
        words = lambda q: subject_page._norm(q).split()  # noqa: E731  (كما يفعل التطبيق)
        assert subject_page._match(words("متتاليات"), "المتتاليات العددية")
        assert subject_page._match(words("عددية متتاليات"), "المتتاليات العددية"), "ترتيب الكلمات حر"
        assert subject_page._match(words("عدديه"), "المتتاليات العددية"), "ة وه سواء"
        assert not subject_page._match(words("فيزياء"), "المتتاليات العددية")
        assert subject_page._match([], "أي شيء"), "بحث فارغ يعرض الكل"
        subject_page._highlight("المتتاليات العددية", ["متتاليات"], 13, False, "#000")
        subject_page._highlight("", ["x"], 13, False, "#000")

    step("البحث العربي (تشكيل/همزات/ترتيب كلمات/تظليل)", t_search)

    def t_catalog():
        assert catalog.entry_year({"title": "بكالوريا 2017"}) == 2017
        assert catalog.entry_year({"year": 2003}) == 2003
        assert catalog.entry_year({"title": "فرض"}) is None
        assert catalog.range_key(2025) == "r2020" and catalog.range_key(2015) == "r2010"
        assert catalog.range_key(2003) == "before"
        u = catalog.abs_url("content/a.pdf")
        assert u.startswith("https://") and u.endswith("/content/a.pdf"), u
        assert catalog.abs_url("https://x.y/z.pdf") == "https://x.y/z.pdf"
        assert catalog.abs_url("") == ""

    step("الفهرس: السنوات والنطاقات والروابط النسبية", t_catalog)

    def t_greet():
        import datetime as dt
        import greeting
        for hour, wd in ((3, 0), (9, 1), (15, 2), (21, 3), (10, 4)):
            now = dt.datetime(2026, 11, 16 + wd, hour)
            h, s = greeting.pick("عبد الرحمن", now, "2026-11-15")
            assert h and s
        assert greeting.pick("", dt.datetime(2026, 11, 20, 9), "2026-10-01")[0].startswith("اشتقنا")
        assert greeting.pick("س", dt.datetime(2026, 11, 20, 9), None, exam=True)[0].startswith("بالتوفيق")
        assert greeting.arabic_date(dt.datetime(2026, 11, 20)) == "الجمعة 20 نوفمبر 2026"

    step("التحيات: كل الفترات والغياب والامتحان", t_greet)

    def t_update_unit():
        import update
        assert update.parse("0.7.10") == (0, 7, 10) and update.parse("") == (0,) and update.parse("v1.2") == (1, 2)
        assert update.is_newer("0.7.1", "0.7.0") and update.is_newer("0.10.0", "0.9.9") and update.is_newer("1", "0.9.9")
        assert update.is_newer("0.7.10", "0.7.9"), "المقارنة يجب أن تكون رقمية لا نصّية (10 أكبر من 9)"
        assert not update.is_newer("0.7.0", "0.7.0") and not update.is_newer("0.6.9", "0.7.0") and not update.is_newer("0.7", "0.7.0")
        assert update.abi("aarch64") == "arm64-v8a" and update.abi("armv7l") == "armeabi-v7a"
        assert update.abi("armv8l") == "armeabi-v7a" and update.abi("x86_64") == "x86_64"
        u = update.apk_url({}, "aarch64")
        assert u.startswith("https://") and u.endswith("/rihla-taallum-arm64-v8a.apk"), "الرابط يجب أن يحمل المعمارية: " + u
        assert update.apk_url({"apk": {"x86_64": "https://x/y.apk"}}, "x86_64") == "https://x/y.apk"
        assert update.check(fetcher=lambda t: {"version": config.APP_VERSION}) is None, "نفس الإصدار ليس تحديثًا"

    step("التحديث: مقارنة الإصدارات رقميًا واختيار APK حسب المعمارية", t_update_unit)

    def t_bars():
        import ui
        a = new_app()
        top = ui.topbar(a)
        first = [c for c in top._args[0]][0]
        assert first.height == ui.TOPBAR_DROP > 0, "الشريط العلوي بلا مسافة إنزال"
        bar = ui.bottom_bar(lambda e: None, lambda e: None)
        heights = [n.height for n in walk(bar) if type(n).__name__ == "Container" and n.height == ui.BAR_LIFT]
        assert heights, "الشريط السفلي بلا مسافة رفع"

    step("مواضع الأيقونات: الشريط العلوي منزول والسفلي مرفوع", t_bars)

    # ---------------------------------------------------------------- [3] شاشة البداية
    print("\n[3] شاشة البداية (ساعة وهمية حتى زر «ابدأ»)")

    def t_intro():
        a = new_app()
        a.ready.set()
        intro.show(a)
        assert a.shown, "intro.show لم تعرض شاشة"
        assert a.page.threads, "لم يُجدوَل خيط الحركة"
        play = next((t for t in a.page.threads if getattr(t, "__name__", "") == "play"), None)
        assert play is not None, "خيط حركة شاشة البداية غير موجود: %s" % [getattr(t, "__name__", t) for t in a.page.threads]

        class Clock:
            t = 0.0

            def time(self):
                return self.t

            def sleep(self, s):
                self.t += s

        real_time = intro.time
        intro.time = Clock()
        try:
            def hook():
                if a.page.updates > 120:
                    raise _Stop()
            a.page.update_hook = hook
            try:
                play()
            except _Stop:
                pass
        finally:
            intro.time = real_time
        assert storage.get("intro_seen") is True, "لم تصل الحركة إلى حالة «ابدأ»"
        tree = list(walk(a.shown[0][0]))
        pill = [n for n in tree if vars(n).get("animate_scale") is not None]
        assert pill, "زر «ابدأ» غير موجود في الشاشة"
        assert callable(vars(pill[0]).get("on_click")), "زر «ابدأ» لم يصر قابلاً للضغط بعد جاهزية التطبيق"
        start_txt = [n for n in tree if type(n).__name__ == "Text" and n._args and n._args[0] == "ابدأ"]
        assert start_txt and start_txt[0].opacity == 1, "نص «ابدأ» لم يظهر"
        n_before = len(a.shown)
        vars(pill[0])["on_click"](None)
        assert len(a.shown) > n_before, "الضغط على «ابدأ» لم ينقل إلى شاشة تالية"

    step("تشغيل الحركة كاملة حتى تفعيل زر «ابدأ»", t_intro)

    # ---------------------------------------------------------------- [4] التجوّل
    print("\n[4] تجوّل المستخدم: ضغط كل زر وكتابة في البحث + مراجعة زر الرجوع، لكل الصفوف")
    stats = {"screens": 0, "clicks": 0, "pops": 0, "navs": 0}
    seen = set()

    def is_root(texts, year_ctx):
        """شاشة جذرية: زر الرجوع فيها يخرج من التطبيق (الغلاف الأول، البداية، المواد، اختيار الصف لأول مرة)."""
        t = " ".join(texts)
        return ("دفتر المذاكرة" in t or "جارٍ التجهيز…" in t or "المعلم ينتظرك." in t
                or ("اختر مرحلتك" in t and not year_ctx))

    def check_back_chain(a, path):
        """يحاكي ضغط زر الرجوع في الهاتف مرارًا: يجب أن ينتهي بشاشة جذرية بلا حلقة ولا خطأ."""
        for _ in range(15):
            if a._back is None:
                break
            a._view_pop()
            stats["pops"] += 1
        else:
            record(path, RuntimeError("سلسلة الرجوع لا تنتهي (حلقة؟)"))
            return
        last_screen, _b, last_year = a.shown[-1]
        if not is_root(all_text(last_screen), a.year):
            record(path, RuntimeError("الرجوع المتتالي توقّف عند شاشة غير جذرية: " + " ".join(all_text(last_screen))[:40]))

    def explore(a, entry, path, depth):
        screen, back, year_ctx = entry
        texts = all_text(screen)
        ALL_TEXT.update(texts)
        fp = fingerprint(screen) + str(year_ctx)
        if fp in seen or depth > 8:
            return
        seen.add(fp)
        stats["screens"] += 1
        if back is None and not is_root(texts, year_ctx):
            record(path, AssertionError("شاشة بلا زر رجوع: " + " ".join(texts)[:50]))
        ev = types.SimpleNamespace(control=None, data=None, page=a.page)

        def restore():
            # الأزرار تغيّر الصف (مثل «الرئيسية»)، فنعيد السياق الذي ظهرت فيه هذه الشاشة
            a.year = year_ctx
            storage.put("year", year_ctx)

        for field in textfields(screen):
            for word in ("متتاليات", "أحمد", "zzzz", ""):
                try:
                    restore()
                    field.value = word
                    vars(field)["on_change"](ev)
                except Exception as ex:  # noqa: BLE001
                    record("%s ← بحث «%s»" % (path, word), ex)
        for label, handler in clickables(screen):
            stats["clicks"] += 1
            restore()
            before = len(a.shown)
            try:
                call(handler, ev)
            except Exception as ex:  # noqa: BLE001
                record("%s ← ضغط «%s»" % (path, label), ex)
                continue
            new = list(a.shown[before:])
            if new:
                stats["navs"] = stats.get("navs", 0) + 1
                try:
                    check_back_chain(a, "%s ← «%s»" % (path, label))
                except Exception as ex:  # noqa: BLE001
                    record("%s ← رجوع بعد «%s»" % (path, label), ex)
            for e2 in new:
                explore(a, e2, "%s ← «%s»" % (path, label), depth + 1)

    def t_walk_year(year_id):
        def run():
            storage.put("cover_done", True)
            storage.put("year", year_id)
            a = new_app()
            a.year = year_id
            a.start()
            assert a.shown, "start() لم تعرض أي شاشة"
            explore(a, a.shown[-1], "الصف " + year_id, 0)
            OPENED_URLS.extend(a.opened)
        return run

    for y in config.YEARS:
        step("الصف %s" % y, t_walk_year(y))

    def t_first_run():
        for k in ("cover_done", "year", "first_page_pending"):
            storage.put(k, None)
        a = new_app()
        a.year = None
        a.start()
        assert a.shown, "الغلاف لم يظهر"
        explore(a, a.shown[-1], "أول تشغيل", 0)

    step("أول تشغيل: الغلاف ← اختيار المرحلة ← الصف", t_first_run)

    def t_notif_targets():
        storage.put("cover_done", True)
        storage.put("year", "m4")
        a = new_app()
        a.year = "m4"
        for n in a.notifications():
            a.open_notification(n)
        assert len(a.notifications()) == 4, "تصفية الإشعارات بالصف خاطئة"

    step("الإشعارات: فتح كل إشعار (رابط/قسم/عادي)", t_notif_targets)

    # ---------------------------------------------------------------- [5] الأصول والروابط
    print("\n[5] الأصول والروابط")

    def t_assets():
        missing = sorted(s for s in SRC_REQUESTS if not (ROOT / "assets" / s).is_file())
        assert not missing, "تُطلب ولا توجد في assets: %s" % missing
        print("      الصور/الصوت المطلوبة فعليًا أثناء التشغيل:", ", ".join(sorted(SRC_REQUESTS)))

    step("كل ما تطلبه الشاشات موجود في assets", t_assets)

    def t_urls():
        assert OPENED_URLS, "لم يُفتح أي رابط أثناء التجوّل"
        bad = sorted({u for u in OPENED_URLS if not str(u).startswith("https://")})
        assert not bad, "روابط غير https: %s" % bad[:3]
        print("      روابط فُتحت: %d (مثال: %s)" % (len(OPENED_URLS), OPENED_URLS[0]))

    step("الروابط المفتوحة كلها https كاملة", t_urls)

    # ---------------------------------------------------------------- [6] الميزات الجديدة
    print("\n[6] العارض والطباعة والتنزيل والتحديث والتسمية")

    def t_viewer_flow():
        assert VIEWER_OPENS, "لم يُفتح العارض أبدًا أثناء التجوّل"
        assert all(viewer_mod.is_pdf(u) for _t, u in VIEWER_OPENS), "العارض فُتح لرابط ليس PDF"
        viewer_urls = {u for _t, u in VIEWER_OPENS}
        stray = [u for u in OPENED_URLS if str(u).lower().endswith(".pdf") and u not in viewer_urls]
        assert not stray, "ملف PDF فُتح خارجيًا دون أن يمرّ بالعارض: %s" % stray[:2]
        assert any("youtu" in str(u) for u in OPENED_URLS), "الفيديو يجب أن يبقى يُفتح خارجيًا"
        print("      فُتح العارض %d مرة، والفيديو ظل خارجيًا" % len(VIEWER_OPENS))

    step("ملفات PDF تفتح في العارض الداخلي، والفيديو خارجيًا", t_viewer_flow)

    def t_print_save():
        # نفتح العارض مباشرة ونضغط الزرّين بأنفسنا
        storage.put("cover_done", True)
        a = new_app()
        a.year = "m4"
        viewer_mod.show(a, "بكالوريا 2025 - رياضيات", "https://x.github.io/rihla-data/content/bac2025.pdf", lambda: None)
        screen = a.shown[-1][0]
        by_tip = {vars(n).get("tooltip"): vars(n)["on_click"] for n in walk(screen) if vars(n).get("tooltip")}
        assert set(by_tip) == {"طباعة", "تنزيل"}, "الزرّان المطلوبان غير موجودين في الأعلى: %s" % list(by_tip)
        PRINT_CALLS.clear(); SAVE_CALLS.clear()
        by_tip["طباعة"](None)
        by_tip["تنزيل"](None)
        assert len(PRINT_CALLS) == 1 and PRINT_CALLS[0][0].startswith(b"%PDF"), "الطباعة لم تصل بايتات الملف"
        assert PRINT_CALLS[0][1] == "bac2025.pdf", PRINT_CALLS[0][1]
        kw = SAVE_CALLS[0]
        assert kw["file_name"] == "bac2025.pdf" and kw["src_bytes"].startswith(b"%PDF"), kw
        assert kw["allowed_extensions"] == ["pdf"], "الحفظ يجب أن يقيّد الامتداد بـ pdf"
        assert vars(a.page.services[0]) is not None and len(a.page.services) == 2, "خدمتا الطباعة والحفظ تُضافان مرة واحدة"
        by_tip["طباعة"](None); by_tip["تنزيل"](None)
        assert len(a.page.services) == 2, "الخدمات تتكرر عند كل ضغطة (تسريب)"
        # الرجوع من العارض يعمل
        called = []
        viewer_mod.show(a, "ملف", "https://x/y.pdf", lambda: called.append(1))
        a._view_pop()
        assert called, "زر الرجوع في الهاتف لا يعيد من العارض"

    step("زرّا الطباعة والتنزيل: يصلهما الملف الصحيح، والرجوع يعمل", t_print_save)

    def t_viewer_names():
        assert viewer_mod.file_name("https://h/a/b%20c.pdf") == "b c.pdf"
        assert viewer_mod.file_name("https://h/a/x", "بكالوريا: 2025/ب") == "بكالوريا 2025ب.pdf"
        assert viewer_mod.is_pdf("https://h/a.PDF") and not viewer_mod.is_pdf("https://youtu.be/x")

    step("أسماء الملفات المحفوظة وتمييز PDF عن الفيديو", t_viewer_names)

    def t_http():
        import http.server, threading
        d = tempfile.mkdtemp()
        (Path(d) / "good.pdf").write_bytes(b"%PDF-1.4 hello" + b"0" * 2000)
        (Path(d) / "fake.pdf").write_bytes(b"<html>error page</html>")
        (Path(d) / "version.json").write_text(json.dumps({"version": "9.9.9", "notes": "ملاحظات"}), encoding="utf-8")
        (Path(d) / "same.json").write_text(json.dumps({"version": config.APP_VERSION}), encoding="utf-8")
        class handler(http.server.SimpleHTTPRequestHandler):
            def __init__(self, *a, **k):
                super().__init__(*a, directory=d, **k)

            def log_message(self, *a):
                pass

        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = "http://127.0.0.1:%d/" % srv.server_address[1]
        try:
            import update
            viewer_mod._CACHE.clear()
            assert orig_fetch_pdf(base + "good.pdf").startswith(b"%PDF"), "جلب PDF سليم فشل"
            assert base + "good.pdf" in viewer_mod._CACHE, "التخزين المؤقت لا يعمل"
            for bad, why in ((base + "fake.pdf", "صفحة HTML بامتداد pdf"), (base + "nope.pdf", "404")):
                try:
                    orig_fetch_pdf(bad)
                except Exception:
                    pass
                else:
                    raise AssertionError("كان يجب رفض: " + why)
            real_max = viewer_mod.PDF_MAX_MB
            viewer_mod.PDF_MAX_MB = 0.001
            try:
                viewer_mod._CACHE.clear()
                orig_fetch_pdf(base + "good.pdf")
            except ValueError:
                pass
            else:
                raise AssertionError("حد الحجم لا يعمل")
            finally:
                viewer_mod.PDF_MAX_MB = real_max
            update.UPDATE_INFO_URL_FALLBACK = ""
            update.UPDATE_INFO_URL = base + "version.json"
            info = update.check()
            assert info and info["version"] == "9.9.9" and info["notes"] == "ملاحظات", info
            update.UPDATE_INFO_URL = base + "same.json"
            assert update.check() is None, "نفس الإصدار يجب ألا يُعرض كتحديث"
            update.UPDATE_INFO_URL = base + "missing.json"
            assert update.check() is None and update.last_error, "غياب version.json يجب أن يُتجاهل بصمت"
        finally:
            srv.shutdown()

    step("خادم HTTP حقيقي: جلب PDF (سليم/مزيّف/404/كبير) وفحص التحديث", t_http)

    def t_update_flow():
        import update
        storage.put("cover_done", True)
        storage.put("seen_notifications", [])
        a = new_app()
        a.year = "m4"
        a.update = update.check(fetcher=lambda t: {"version": "9.9.9", "notes": "جديد"})
        ns = a.notifications()
        assert ns[0].get("update") and "9.9.9" in ns[0]["title"], "إشعار التحديث ليس أول القائمة"
        before = a.unread_count()
        a.open_notification(ns[0])
        assert any(str(u).endswith(".apk") and "arm64" in u or str(u).endswith(".apk") for u in a.opened), "لم يُفتح رابط الـAPK"
        assert a.unread_count() == before - 1, "إشعار التحديث لم يُعلَّم كمقروء"
        a.update = None
        assert not any(n.get("update") for n in a.notifications()), "إشعار التحديث يبقى بلا تحديث"

    step("إشعار التحديث: أول القائمة ← الضغط يفتح رابط APK ← يُعلَّم مقروءًا", t_update_flow)

    def t_check_update_method():
        import update
        a = new_app()
        real = update.check
        try:
            update.check = lambda *x, **k: {"version": "8.8.8", "notes": "", "apk_url": "https://x/y.apk"}
            orig_check_update(a)
            assert a.update and a.update["version"] == "8.8.8", "فحص التحديث عند البدء لا يملأ app.update"
            update.check = lambda *x, **k: None
            orig_check_update(a)
            assert a.update is None
        finally:
            update.check = real

    step("فحص التحديث عند بدء التطبيق (خيط الخلفية) يملأ app.update", t_check_update_method)

    def t_drive_notice():
        import update
        drive = "https://drive.google.com/file/d/ABC/view?usp=sharing"
        # (إشعار، هل هو تحديث؟)
        cases = [
            ({"title": "تحديث التطبيق", "url": drive}, True),                       # حالتك: رابط Drive قديم
            ({"title": "تحديث جديد", "body": "حمّل نسخة التطبيق", "url": drive}, True),
            ({"title": "أي عنوان", "update": True, "url": drive}, True),            # علامة صريحة
            ({"title": "أي عنوان", "type": "update"}, True),
            ({"title": "تحديث ملف الرياضيات", "url": drive}, False),               # ليس تحديث تطبيق
            ({"title": "تحديث التطبيق", "url": "https://example.com/x"}, False),    # ليس Drive ولا علامة
            ({"title": "ملخص جديد", "url": drive}, False),
        ]
        for n, want in cases:
            assert update.is_update_notice(n) == want, "تصنيف خاطئ: %s" % n

        storage.put("cover_done", True)
        a = new_app()
        a.year = "m4"
        # 1) لا يوجد إصدار أحدث مكتشف + إشعار تحديث برابط Drive ← يجب أن يُفتح GitHub لا Drive
        a.update = None
        a.open_notification({"id": "x1", "title": "تحديث التطبيق", "url": drive})
        assert a.opened and "drive.google.com" not in a.opened[-1], "ما زال يفتح Drive: %s" % a.opened
        assert a.opened[-1].startswith("https://github.com/") and a.opened[-1].endswith(".apk"), a.opened[-1]
        # 2) إشعار Drive عادي (ملف) يبقى يفتح رابطه
        a.opened.clear()
        a.open_notification({"id": "x2", "title": "تحديث ملف الرياضيات", "url": drive})
        assert a.opened == [drive], "إشعار الملف العادي يجب أن يفتح رابطه: %s" % a.opened

    step("إشعار التحديث برابط Drive يفتح رابط GitHub، وإشعار الملف العادي يبقى كما هو", t_drive_notice)

    def t_no_back_toast():
        a = new_app()
        toasts = []
        a._toast = lambda text: toasts.append(text)
        called = []
        a._back = lambda: called.append(1)
        a._view_pop()
        assert called, "زر الرجوع لا ينفّذ الرجوع"
        assert not toasts, "ما زالت تظهر رسالة عند الرجوع: %s" % toasts

    step("زر الرجوع يعمل بلا أي رسالة تشخيص تظهر للمستخدم", t_no_back_toast)

    def t_refresh():
        a = new_app()
        a.year = "m4"
        newer = json.loads(json.dumps(cat))
        newer["notifications"].append({"id": "n9", "title": "إشعار جديد", "date": "2026-11-21"})
        catalog.fetch = lambda timeout=8: (newer, "online")
        rendered = []
        a.refresh_catalog(force=True, rerender=lambda: rendered.append(1))
        a.page.threads[-1]()
        assert rendered and any(n.get("id") == "n9" for n in a.catalog["notifications"]), "المحتوى الجديد لم يصل"
        rendered.clear()
        a.refresh_catalog(force=True, rerender=lambda: rendered.append(1))
        a.page.threads[-1]()
        assert not rendered, "لا يجب إعادة الرسم إن لم يتغير شيء"
        n_threads = len(a.page.threads)
        a.refresh_catalog()  # أقل من 60 ثانية: لا جلب
        assert len(a.page.threads) == n_threads, "التحديث الخلفي لا يحترم المهلة الدنيا"
        catalog.fetch = lambda timeout=8: (cat, "online")

    step("تحديث المحتوى في الخلفية: يصل الجديد، ولا إعادة رسم بلا تغيّر، ومهلة 60 ث", t_refresh)

    def t_open_url_service():
        storage.put("cover_done", True)
        a = new_app()
        del a.open_url  # نختبر الدالة الحقيقية لا المقلَّد
        n0 = len(a.page.services)
        a.open_url("https://example.com/a")
        a.open_url("https://example.com/b")
        assert LAUNCHED[-2:] == ["https://example.com/a", "https://example.com/b"], "الرابط لم يُفتح: %s" % LAUNCHED
        assert len(a.page.services) == n0 + 1, "UrlLauncher يجب أن يُسجَّل في page.services مرة واحدة فقط"
        toasts = []
        a._toast = lambda t: toasts.append(t)
        sys.modules["flet"].UrlLauncher.fail = True
        try:
            a.open_url("https://example.com/c")
        finally:
            sys.modules["flet"].UrlLauncher.fail = False
        assert toasts and "تعذّر" in toasts[0], "فشل الفتح يجب أن يُخبر المستخدم: %s" % toasts
        a.open_url("")
        assert "" not in LAUNCHED

    step("فتح الروابط الخارجية: UrlLauncher مسجَّل مرة واحدة، والفشل يظهر للمستخدم", t_open_url_service)

    def t_viewer_errors():
        import urllib.error
        r = viewer_mod.reason
        e404 = r(urllib.error.HTTPError("u", 404, "nf", {}, None), "https://h/c/bac2025.pdf")
        assert "404" in e404 and "bac2025.pdf" in e404 and "غير موجود" in e404, e404
        assert "503" in r(urllib.error.HTTPError("u", 503, "x", {}, None), "https://h/a.pdf")
        assert "الاتصال" in r(urllib.error.URLError("dns"), "https://h/a.pdf")
        assert "PDF" in r(ValueError("الرابط لا يعيد ملف PDF صالحًا"), "https://h/a.pdf")
        # الشاشة نفسها تعرض السبب (404) ثم تعرض الحجم عند النجاح
        storage.put("cover_done", True)
        a = new_app()
        a.year = "s3"

        def boom(url, timeout=25):
            raise urllib.error.HTTPError(url, 404, "nf", {}, None)

        keep = viewer_mod.fetch_pdf
        viewer_mod.fetch_pdf = boom
        try:
            viewer_mod.show(a, "اختبار", "https://x/content/zz.pdf", lambda: None)
        finally:
            viewer_mod.fetch_pdf = keep
        txt_err = " ".join(all_text(a.shown[-1][0]))
        assert "404" in txt_err and "zz.pdf" in txt_err, "الشاشة لا تعرض سبب الفشل: " + txt_err
        viewer_mod.show(a, "اختبار", "https://x/content/ok.pdf", lambda: None)
        txt_ok = " ".join(all_text(a.shown[-1][0]))
        assert "حُمّل الملف" in txt_ok and "KB" in txt_ok, "سطر حجم الملف غير ظاهر: " + txt_ok

    step("العارض يعرض سبب الفشل (404/503/اتصال) وحجم الملف عند النجاح", t_viewer_errors)

    def t_update_sources():
        import http.server, threading, update
        d = tempfile.mkdtemp()
        (Path(d) / "version.json").write_text(json.dumps({"version": "9.9.9"}), encoding="utf-8")

        class H(http.server.SimpleHTTPRequestHandler):
            def __init__(self, *a, **k):
                super().__init__(*a, directory=d, **k)

            def log_message(self, *a):
                pass

        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = "http://127.0.0.1:%d/" % srv.server_address[1]
        keep = (update.UPDATE_INFO_URL, update.UPDATE_INFO_URL_FALLBACK)
        try:
            update.UPDATE_INFO_URL = "http://127.0.0.1:1/dead.json"          # الأساسي معطّل (كأنه محجوب)
            update.UPDATE_INFO_URL_FALLBACK = base + "version.json"          # الاحتياطي يعمل
            info = update.check(timeout=3)
            assert info and info["version"] == "9.9.9", "لم يُجرَّب المصدر الاحتياطي: %s" % update.last_error
            update.UPDATE_INFO_URL_FALLBACK = "http://127.0.0.1:1/dead2.json"
            assert update.check(timeout=3) is None and update.last_error, "كل المصادر معطّلة يجب أن تعطي None بلا انهيار"
        finally:
            update.UPDATE_INFO_URL, update.UPDATE_INFO_URL_FALLBACK = keep
            srv.shutdown()

    step("فحص التحديث: إن تعطّل المصدر الأساسي يُجرَّب الاحتياطي، وبلا انهيار إن تعطّلا", t_update_sources)

    def t_version_shown():
        assert ("الإصدار %s" % config.APP_VERSION) in ALL_TEXT, "رقم الإصدار غير ظاهر في أي شاشة"

    step("رقم الإصدار ظاهر في شاشة المواد", t_version_shown)

    def t_kids_card():
        import ui
        storage.put("cover_done", True)
        a = new_app()
        a.year = "m4"
        bar = a.bottom_bar()
        # 1) الترتيب: الرئيسية ← الأطفال ← اسأل المعلم
        rows = [n for n in walk(bar) if type(n).__name__ == "Row" and n._args and isinstance(n._args[0], list) and len(n._args[0]) == 3]
        assert rows, "لا يوجد صف بثلاث خلايا في الشريط السفلي"
        cells = rows[0]._args[0]
        t = [" ".join(all_text(c)) for c in cells]
        assert "الرئيسية" in t[0] and ui.KIDS_LABEL in t[1] and "اسأل المعلم" in t[2], "ترتيب الخلايا خطأ: %s" % t
        assert ui.KIDS_LABEL == "أقل من 5 سنوات"
        assert a._kids_pending is not None and a._kids is None
        # 2) تسجيل البطاقة عند العرض: الحالية فقط هي المتحركة
        a.show(bar)
        card = a._kids
        assert card is not None and a._kids_pending is None, "البطاقة لم تُسجَّل عند العرض"
        a.show(ft_container())            # شاشة بلا شريط أطفال (مثل العارض)
        assert a._kids is None, "بطاقة الشاشة السابقة ما زالت تُحرَّك (تسريب)"
        a.show(bar2 := a.bottom_bar())
        assert a._kids is not None and a._kids is not card
        card = a._kids
        # 3) الحركة: تتبدّل القيم بين النبضات بلا أخطاء
        seen = []
        for _ in range(8):
            a._tick_once()
            seen.append((card.body.offset.y, card.body.scale, tuple(round(st.opacity, 2) for st in card.stars)))
        assert len({x[0] for x in seen}) == 2, "الطفو لا يتبدّل: %s" % seen[:3]
        assert len({x[1] for x in seen}) == 2, "التنفّس لا يتبدّل"
        assert len({x[2] for x in seen}) >= 3, "النجوم لا تلمع"
        rots = {round(card.body.rotate.angle, 4) for _ in [0]} if card.body.rotate is not None and hasattr(card.body.rotate, "angle") else {0}
        assert len(card.stars) == 4
        # 4) نبضة واحدة مشتركة (لا خيط لكل شاشة)
        n_threads = len(a.page.threads)
        a._start_ticker(); a._start_ticker()
        assert len(a.page.threads) == n_threads, "يُشغَّل أكثر من خيط حركة"
        # 5) القفزة عند اللمس: تنكمش ثم تتضخم ثم تعود إلى 1
        scales = []
        card._update = lambda: scales.append(card.body.scale)
        card.pop(sleep=lambda x: None)
        assert scales == [0.88, 1.12, 1.0], "تسلسل القفزة: %s" % scales
        # 6) الضغط على البطاقة يجدول القفزة، وKIDS_URL إن وُجد يُفتح
        import app as app_m
        before = len(a.page.threads)
        vars(card.control)["on_click"](None)
        assert len(a.page.threads) == before + 1, "الضغط لم يجدول القفزة"
        app_m.KIDS_URL = "https://example.com/kids"
        try:
            a.opened.clear()
            vars(card.control)["on_click"](None)
            assert a.opened == ["https://example.com/kids"], a.opened
        finally:
            app_m.KIDS_URL = ""
        # 7) الصورة خفيفة وموجودة
        f = ROOT / "assets" / "kids.png"
        assert f.is_file() and f.stat().st_size < 150 * 1024, "kids.png ثقيلة: %.0f KB" % (f.stat().st_size / 1024)
        # 8) فشل الحركة لا يُسقط التطبيق
        card.tick = lambda n: (_ for _ in ()).throw(RuntimeError("boom"))
        a._tick_once()

    step("بطاقة «أقل من 5 سنوات»: الترتيب والحركة والقفزة وتسجيل البطاقة الحالية فقط", t_kids_card)

    def t_texts():
        assert "أقل من 5 سنوات" in ALL_TEXT, "عنوان بطاقة الأطفال لم يظهر في أي شاشة"
        assert "امتحانات وحلول" in ALL_TEXT, "الاسم الجديد «امتحانات وحلول» لم يظهر في أي شاشة"
        old = [t for t in ALL_TEXT if "وتمارين" in t]
        assert not old, "بقايا الاسم القديم: %s" % old

    step("التسمية: «امتحانات وحلول» ظاهرة ولا أثر لـ «وتمارين»", t_texts)

    print("\nشاشات مختلفة زُرتها: %d | ضغطات نُفّذت: %d (منها %d انتقلت إلى شاشة) | خطوات «رجوع» الهاتف المحاكاة: %d" % (stats["screens"], stats["clicks"], stats["navs"], stats["pops"]))
    return report()


def report():
    print("\n" + "=" * 60)
    if FAILURES:
        uniq = {}
        for p, e in FAILURES:
            uniq.setdefault(e, p)
        print("❌ %d خطأ مختلف:" % len(uniq))
        for e, p in list(uniq.items())[:15]:
            print("   •", e)
            print("       المسار:", p)
        print("\nلا تبدأ البناء قبل إصلاح هذه الأخطاء.")
        return 1
    print("✅ اختبار الدخان نجح: كل الشاشات تعمل والتنقل سليم.")
    print("   الخطوة التالية: flet run main.py (للتأكد على Flet الحقيقي).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
