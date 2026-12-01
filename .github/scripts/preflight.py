#!/usr/bin/env python3
"""فاحص ما قبل البناء (مكتبة بايثون القياسية فقط، يعمل في ثوانٍ).

الاستعمال من جذر المشروع:
    python .github/scripts/preflight.py            # فحص عادي
    python .github/scripts/preflight.py --release  # صارم: أعلام التجربة تُعدّ أخطاء

يفحص: الهيكل (screens وassets)، الصياغة، الاستيرادات المحلية وأسماؤها، الدورات في الاستيراد،
الحزم الخارجية مقابل requirements، مراجع الصور والصوت، إعدادات config، pyproject، وحجم الحزمة.
رمز الخروج 1 إن وُجد خطأ، وإلا 0.
"""
import ast
import re
import sys
from pathlib import Path


# على Windows (خصوصًا بإعدادات فرنسية) يكون ترميز المخرجات المحوَّلة (Tee-Object أو >) قديمًا ولا يعرف العربية
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass
ROOT = Path(__file__).resolve().parents[2]
ERR, WARN, OK = [], [], []

ROOT_REQUIRED = ["main.py", "app.py", "catalog.py", "config.py", "greeting.py", "storage.py", "ui.py",
                 "pyproject.toml", "requirements.txt"]
SCREENS_REQUIRED = ["__init__.py", "cover.py", "intro.py", "notifications.py",
                    "subject_page.py", "subjects.py", "year.py"]
# أصول يحتاجها flet build نفسه (أيقونة التطبيق وشاشة التحميل)
BUILD_ASSETS = ["icon.png", "splash.png"]
BAD_DIRS = {"content": "ملفات المحتوى مكانها مستودع rihla-data، وتتضخم بها الحزمة",
            "build": "مخلفات بناء قديمة", ".flet": "مخلفات بناء قديمة",
            "venv": "بيئة افتراضية", "venv_new": "بيئة افتراضية", ".venv": "بيئة افتراضية"}
SIZE_WARN_MB = 25
FILE_WARN_MB = 5
SKIP_DIRS = {".git", ".github", "__pycache__", "build", ".flet", "venv", "venv_new", ".venv", "node_modules"}


def err(msg):
    ERR.append(msg)


def warn(msg):
    WARN.append(msg)


def ok(msg):
    OK.append(msg)


def py_files():
    out = [p for p in ROOT.glob("*.py")]
    out += [p for p in (ROOT / "screens").glob("*.py")] if (ROOT / "screens").is_dir() else []
    return sorted(out)


def rel(p):
    return p.relative_to(ROOT).as_posix()


# ---------------------------------------------------------------- 1) الهيكل
def check_structure():
    missing = [f for f in ROOT_REQUIRED if not (ROOT / f).is_file()]
    if missing:
        err("ملفات أساسية ناقصة في الجذر: " + ", ".join(missing))
    sdir = ROOT / "screens"
    if not sdir.is_dir():
        err("مجلد screens غير موجود! هذا هو سبب الشاشة السوداء السابقة (ModuleNotFoundError).")
    else:
        miss = [f for f in SCREENS_REQUIRED if not (sdir / f).is_file()]
        if miss:
            err("screens ينقصه: " + ", ".join(miss))
    # كشف «التسطيح»: ملفات الشاشات في الجذر بدل screens
    stray = [f for f in SCREENS_REQUIRED if f != "__init__.py" and (ROOT / f).is_file()]
    if stray:
        err("ملفات شاشات في الجذر (مكانها screens/): " + ", ".join(stray) +
            "  ← هذا بالضبط ما حدث عند الرفع المسطّح إلى GitHub")
    if not missing and sdir.is_dir() and not stray and not [f for f in SCREENS_REQUIRED if not (sdir / f).is_file()]:
        ok("هيكل المشروع سليم (الجذر + screens بملفاته السبعة)")
    for name, why in BAD_DIRS.items():
        if (ROOT / name).is_dir():
            warn("المجلد %s/ داخل المشروع: %s" % (name, why))
    if not (ROOT / ".gitignore").is_file():
        warn("لا يوجد .gitignore (قد تُرفع مجلدات build وvenv إلى GitHub)")


# ---------------------------------------------------------------- 2) الحجم
def check_size():
    total = 0
    big = []
    for p in ROOT.rglob("*"):
        if not p.is_file():
            continue
        parts = set(p.relative_to(ROOT).parts[:-1])
        if parts & SKIP_DIRS:
            continue
        size = p.stat().st_size
        total += size
        if size > FILE_WARN_MB * 1024 * 1024:
            big.append("%s (%.1f MB)" % (rel(p), size / 1048576))
    mb = total / 1048576
    if big:
        warn("ملفات كبيرة ستدخل الـAPK: " + ", ".join(big))
    if mb > SIZE_WARN_MB:
        warn("حجم المشروع %.1f MB (الأفضل أقل من %d MB)" % (mb, SIZE_WARN_MB))
    else:
        ok("حجم المشروع %.1f MB" % mb)


# ---------------------------------------------------------------- 3) الصياغة + الاستيراد
def load_trees():
    trees = {}
    for p in py_files():
        try:
            raw = p.read_bytes()
            trees[p] = ast.parse(raw.decode("utf-8"), filename=str(p))
        except SyntaxError as e:
            err("خطأ صياغة في %s سطر %s: %s" % (rel(p), e.lineno, e.msg))
        except UnicodeDecodeError:
            err("%s ليس بترميز UTF-8" % rel(p))
    if not [m for m in ERR if "صياغة" in m or "UTF-8" in m]:
        ok("صياغة %d ملف بايثون سليمة" % len(trees))
    return trees


def top_level_names(tree):
    names = set()
    for n in tree.body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(n.name)
        elif isinstance(n, ast.Assign):
            for t in n.targets:
                for x in ast.walk(t):
                    if isinstance(x, ast.Name):
                        names.add(x.id)
        elif isinstance(n, (ast.AnnAssign, ast.AugAssign)) and isinstance(n.target, ast.Name):
            names.add(n.target.id)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            for a in n.names:
                names.add((a.asname or a.name).split(".")[0])
        elif isinstance(n, (ast.If, ast.Try)):  # تعريفات داخل if/try على مستوى الوحدة
            for x in ast.walk(n):
                if isinstance(x, (ast.FunctionDef, ast.ClassDef)):
                    names.add(x.name)
                elif isinstance(x, ast.Assign):
                    for t in x.targets:
                        if isinstance(t, ast.Name):
                            names.add(t.id)
    return names


def declared_deps():
    deps = set()
    for f in ("requirements.txt",):
        p = ROOT / f
        if p.is_file():
            for line in p.read_text(encoding="utf-8").splitlines():
                line = line.split("#")[0].strip()
                if line:
                    deps.add(re.split(r"[<>=!~\[; ]", line, 1)[0].lower().replace("-", "_"))
    return deps


def check_imports(trees):
    local_mods = {p.stem: p for p in trees if p.parent == ROOT}
    screen_mods = {p.stem: p for p in trees if p.parent == ROOT / "screens"}
    names_of = {p: top_level_names(t) for p, t in trees.items()}
    deps = declared_deps()
    stdlib = set(sys.stdlib_module_names) if hasattr(sys, "stdlib_module_names") else set()
    graph = {p.stem if p.parent == ROOT else "screens." + p.stem: set() for p in trees}
    problems_before = len(ERR)
    third = {}

    for path, tree in trees.items():
        me = path.stem if path.parent == ROOT else "screens." + path.stem
        top_ids = {id(n) for n in tree.body}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                targets = [(a.name, None) for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                targets = [(node.module, [a.name for a in node.names])]
            else:
                continue
            for mod, names in targets:
                head = (mod or "").split(".")[0]
                where = "%s:%d" % (rel(path), node.lineno)
                if head == "screens":
                    if names:
                        for n in names:
                            if n != "*" and n not in screen_mods and n not in names_of.get(ROOT / "screens" / "__init__.py", set()):
                                err("%s: from screens import %s ← لا يوجد screens/%s.py" % (where, n, n))
                            elif n in screen_mods and id(node) in top_ids:
                                graph[me].add("screens." + n)
                    continue
                if head in local_mods:
                    target = local_mods[head]
                    if id(node) in top_ids:
                        graph[me].add(head)
                    for n in names or []:
                        if n != "*" and n not in names_of[target]:
                            err("%s: from %s import %s ← الاسم غير معرّف في %s.py" % (where, head, n, head))
                elif head in screen_mods and path.parent == ROOT:
                    err("%s: import %s ← هذه وحدة شاشة، استعمل from screens import %s" % (where, head, head))
                elif head and head not in stdlib:
                    third.setdefault(head, where)

    for head, where in sorted(third.items()):
        if head.lower().replace("-", "_") not in deps:
            err("%s: الحزمة الخارجية «%s» غير مذكورة في requirements.txt" % (where, head))

    # دورات الاستيراد على مستوى الوحدة
    def find_cycle():
        state = {}

        def dfs(u, stack):
            state[u] = 1
            for v in graph.get(u, ()):
                if state.get(v) == 1:
                    return stack[stack.index(v):] + [v] if v in stack else [u, v]
                if v not in state:
                    c = dfs(v, stack + [v])
                    if c:
                        return c
            state[u] = 2
            return None

        for n in list(graph):
            if n not in state:
                c = dfs(n, [n])
                if c:
                    return c
        return None

    cyc = find_cycle()
    if cyc:
        err("دورة استيراد دائرية: " + " → ".join(cyc))
    if len(ERR) == problems_before:
        ok("كل الاستيرادات المحلية تُحلّ وأسماؤها معرّفة، بلا دورات، والحزم الخارجية مصرَّح بها")


# ---------------------------------------------------------------- 4) الأصول
ASSET_RE = re.compile(r"""["']([\w\-./]+\.(?:png|jpe?g|webp|gif|wav|mp3|ogg|ttf|otf))["']""", re.I)


def check_assets(trees):
    adir = ROOT / "assets"
    if not adir.is_dir():
        err("مجلد assets غير موجود (الصور والخطوط والصوت)")
        return
    refs = {}
    for path in trees:
        for m in ASSET_RE.finditer(path.read_text(encoding="utf-8")):
            refs.setdefault(m.group(1), rel(path))
    refs = {k: v for k, v in refs.items() if not k.startswith(("http", "assets/"))}
    miss, soft, seen_fonts = [], [], set()
    for name, where in sorted(refs.items()):
        if name.lower().endswith((".ttf", ".otf")):
            # الخطوط يبحث عنها الكود داخل assets/fonts ويتعامل مع غيابها بأمان
            base = Path(name).name
            if base in seen_fonts:
                continue
            seen_fonts.add(base)
            if not ((adir / "fonts" / base).is_file() or (adir / name).is_file()):
                soft.append("%s (مذكور في %s)" % (base, where))
        elif not (adir / name).is_file():
            matches = list(adir.rglob(Path(name).name))
            if not matches:
                miss.append("%s (مذكور في %s)" % (name, where))
    for name in BUILD_ASSETS:
        if not (adir / name).is_file():
            miss.append("%s (يحتاجه flet build)" % name)
    sp = adir / "splash.png"
    if sp.is_file() and sp.stat().st_size > 20 * 1024:
        warn("splash.png حجمه %.0f KB: يُفترض أن يكون مربعًا سادة بلون خلفية شاشة البداية (#06185A) "
             "كي لا يظهر شعار قبل التطبيق" % (sp.stat().st_size / 1024))
    if miss:
        err("أصول ناقصة في assets: " + "; ".join(miss))
    else:
        ok("كل الصور والصوت المذكورة في الكود موجودة في assets (%d مرجع + أيقونة وشاشة تحميل)" % len(refs))
    for s_ in soft:
        warn("خط اختياري غير موجود في assets/fonts: " + s_ + " (يعمل التطبيق بالخط الافتراضي)")


# ---------------------------------------------------------------- 5) الإعدادات
def check_config():
    sys.path.insert(0, str(ROOT))
    try:
        import config as cfg
    except Exception as e:  # noqa: BLE001
        err("تعذّر استيراد config.py: %s: %s" % (type(e).__name__, e))
        return
    n0 = len(ERR)
    wa = getattr(cfg, "TEACHER_WHATSAPP", "")
    if wa and not re.fullmatch(r"\d{8,15}", wa):
        err("TEACHER_WHATSAPP يجب أن يكون أرقامًا فقط بصيغة دولية بلا + (الحالي: %r)" % wa)
    url = getattr(cfg, "CATALOG_URL", "")
    if url and not (url.startswith("https://") and url.endswith(".json")):
        err("CATALOG_URL يجب أن يبدأ بـ https:// وينتهي بـ .json (الحالي: %r)" % url)
    fb = getattr(cfg, "FACEBOOK_URL", "")
    if fb and not fb.startswith("https://"):
        err("FACEBOOK_URL يجب أن يبدأ بـ https://")
    names, colors, by_year = cfg.SUBJECT_NAMES, cfg.SUBJECT_COLORS, cfg.SUBJECTS_BY_YEAR
    for y, sids in by_year.items():
        for sid in sids:
            if sid not in names:
                err("المادة %r في الصف %s ليس لها اسم في SUBJECT_NAMES" % (sid, y))
            if sid not in colors:
                warn("المادة %r ليس لها لون في SUBJECT_COLORS (يُستعمل الأزرق)" % sid)
    for y in cfg.YEARS:
        if y not in by_year:
            err("الصف %s ليس له قائمة مواد في SUBJECTS_BY_YEAR" % y)
    for y in getattr(cfg, "TRACK_LABELS", {}):
        if y not in cfg.YEARS:
            err("TRACK_LABELS فيها صف غير معروف: %s" % y)
    ranges = cfg.EXAM_RANGES
    for yr in (1999, 2009, 2010, 2019, 2020, 2026, 2030):
        hits = [k for k, _t, lo, hi in ranges if lo <= yr <= hi]
        if len(hits) != 1:
            err("EXAM_RANGES: السنة %d تقع في %d نطاقات (يجب نطاق واحد)" % (yr, len(hits)))
    ver = getattr(cfg, "APP_VERSION", "")
    if not re.fullmatch(r"\d+\.\d+\.\d+", ver or ""):
        err("APP_VERSION يجب أن يكون بصيغة 1.2.3 (الحالي: %r)" % ver)
    info = getattr(cfg, "UPDATE_INFO_URL", "")
    apk = getattr(cfg, "UPDATE_APK_URL", "")
    if not info.startswith("https://") or not info.endswith("version.json"):
        err("UPDATE_INFO_URL يجب أن يكون https وينتهي بـ version.json (الحالي: %r)" % info)
    if not apk.startswith("https://") or "{abi}" not in apk or not apk.endswith(".apk"):
        err("UPDATE_APK_URL يجب أن يكون https ويحتوي {abi} وينتهي بـ .apk (الحالي: %r)" % apk)
    notes = ROOT / "release_notes.txt"
    if not notes.is_file() or not notes.read_text(encoding="utf-8").strip():
        warn("release_notes.txt ناقص أو فارغ (يظهر نصه للمستخدم في إشعار التحديث)")
    if len(ERR) == n0:
        ok("config.py متسق (%d صفًا، %d مادة، روابط وأرقام وإصدار %s صحيحة)" % (len(cfg.YEARS), len(names), ver))


# ---------------------------------------------------------------- 6) أعلام التجربة
def flag_value(path, name):
    try:
        for n in ast.parse(path.read_text(encoding="utf-8")).body:
            if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in n.targets):
                if isinstance(n.value, ast.Constant):
                    return n.value.value
    except Exception:  # noqa: BLE001
        pass
    return None


def check_release_flags(release):
    flags = [("config.py", "DEBUG_BACK", "رسائل تشخيص عند كل ضغطة على زر الرجوع"),
             ("config.py", "DEBUG", "سطر تشخيصي أسفل شاشة المواد"),
             ("config.py", "SHOW_SOURCE", "عرض مصدر المحتوى"),
             ("screens/intro.py", "ALWAYS_FULL", "المشهد الكامل مع الصوت في كل تشغيل")]
    on = []
    for f, name, why in flags:
        if flag_value(ROOT / f, name) is True:
            on.append("%s.%s=True (%s)" % (f, name, why))
    if on:
        (err if release else warn)("أعلام التجربة ما زالت مفعّلة: " + "; ".join(on))
    else:
        ok("أعلام التجربة كلها مُطفأة (جاهز للإصدار)")


# ---------------------------------------------------------------- 7) pyproject
def check_pyproject():
    p = ROOT / "pyproject.toml"
    if not p.is_file():
        return
    text = p.read_text(encoding="utf-8")
    data = None
    try:
        import tomllib
        data = tomllib.loads(text)
    except Exception:  # noqa: BLE001
        pass
    n0 = len(ERR)
    if data is not None:
        proj = data.get("project", {})
        try:
            import config as _cfg
            if proj.get("version") != _cfg.APP_VERSION:
                err("إصدار pyproject.toml (%s) لا يطابق APP_VERSION في config.py (%s): "
                    "بهذا لن يظهر التحديث أو سيظهر دائمًا" % (proj.get("version"), _cfg.APP_VERSION))
        except Exception:  # noqa: BLE001
            pass
        name = proj.get("name", "")
        if not re.fullmatch(r"[a-z0-9][a-z0-9\-_]*", name):
            err("project.name يجب أن يكون لاتينيًا صغيرًا (الحالي: %r)" % name)
        deps = [d.lower() for d in proj.get("dependencies", [])]
        if not any(d.startswith("flet") for d in deps):
            err("dependencies في pyproject لا تحتوي flet")
        flet = data.get("tool", {}).get("flet", {})
        org = flet.get("org", "")
        if org and not re.fullmatch(r"[a-z][a-z0-9]*(\.[a-z][a-z0-9]*)+", org):
            err("tool.flet.org يجب أن يكون بصيغة com.example (الحالي: %r)" % org)
        pdeps = {re.split(r"[<>=!~\[; ]", d, 1)[0].replace("-", "_") for d in deps}
        rdeps = declared_deps()
        if pdeps != rdeps:
            warn("pyproject وrequirements.txt مختلفان: %s ≠ %s" % (sorted(pdeps), sorted(rdeps)))
    else:
        warn("تعذّر قراءة pyproject بالتحليل الدقيق (يحتاج Python 3.11+)")
    if len(ERR) == n0:
        ok("pyproject.toml وrequirements.txt متسقان")


# ---------------------------------------------------------------- تشغيل
def main():
    release = "--release" in sys.argv
    check_structure()
    trees = load_trees()
    check_imports(trees)
    check_assets(trees)
    check_config()
    check_release_flags(release)
    check_pyproject()
    check_size()

    print("=" * 60)
    print("فحص ما قبل البناء%s  —  %s" % (" (وضع الإصدار)" if release else "", ROOT))
    print("=" * 60)
    for m in OK:
        print("✅", m)
    for m in WARN:
        print("⚠️ ", m)
    for m in ERR:
        print("❌", m)
    print("-" * 60)
    print("النتيجة: %d نجاح، %d تحذير، %d خطأ" % (len(OK), len(WARN), len(ERR)))
    if ERR:
        print("لا تبدأ البناء قبل إصلاح الأخطاء ❌")
        return 1
    print("يمكنك الانتقال إلى الخطوة التالية ✅")
    return 0


if __name__ == "__main__":
    sys.exit(main())
