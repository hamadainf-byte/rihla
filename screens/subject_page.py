"""صفحة المادة (ثيم الكرّاس): دروس وملخصات (بحث + نصفان)، والامتحانات والحلول بالسنوات."""
import re

import flet as ft

import catalog
from config import BLUE, EXAM_RANGES, INK, LINE, MARK, MUTED, RED, SUBJECT_NAMES
from screens import viewer
from ui import (WHITE, border, bottom_bar, card, center, header, icon, index_card, make, ribbon, screen,
                spacer, sticky, txt, underline)


def _data(app, sid):
    return catalog.year_content(catalog.find_subject(app.catalog, sid), app.year)


def _link(it):
    v = it.get("video")
    if isinstance(v, str) and v:
        return catalog.abs_url(v)
    return catalog.abs_url(it.get("url") or it.get("pdf") or "")


def _mark(it):
    link = _link(it)
    video = bool(it.get("video")) or "youtu" in link
    name = "play_circle_outline_rounded" if video else "picture_as_pdf_rounded"
    return icon(name, color=BLUE if link else MUTED)


def _open(app, it, title, back):
    """ملف PDF يُعرض داخل التطبيق (مع الطباعة والتنزيل)، والفيديو وغيره يُفتح خارجيًا."""
    link = _link(it)
    if not link:
        return
    if viewer.is_pdf(link):
        viewer.show(app, title or it.get("title") or "ملف", link, back)
    else:
        app.open_url(link)


def _entry_card(app, it, title=None, subtitle=None, back=None):
    link = _link(it)
    sub = subtitle or " • ".join(x for x in (it.get("type"), it.get("term")) if x)
    return card(
        title or it.get("title", ""),
        subtitle=sub or None,
        trailing=_mark(it),
        enabled=bool(link),
        on_click=lambda e, it=it: _open(app, it, title or it.get("title"), back),
    )


def _ribbon(app):
    return ribbon(app, app.go_year)


# ---------- الصفحة الرئيسية للمادة ----------
def show(app, sid):
    def tile(label, handler):
        return ft.Container(
            txt(label, 16, True, BLUE, ft.TextAlign.CENTER),
            bgcolor="#FFFDF6",
            border=border(BLUE, 1.5),
            border_radius=10,
            height=72,
            alignment=center(),
            expand=True,
            ink=True,
            on_click=handler,
        )

    body = ft.Column(
        [
            header(SUBJECT_NAMES.get(sid, ""), app.go_subjects),
            underline(),
            spacer(28),
            ft.Row(
                [
                    tile("دروس وملخصات", lambda e: lessons_summaries(app, sid)),
                    tile("امتحانات وحلول", lambda e: exams_years(app, sid)),
                ],
                spacing=12,
            ),
        ],
        scroll=ft.ScrollMode.AUTO,
        spacing=0,
    )
    app.show(
        screen(body, app.bottom_bar(), _ribbon(app), ribbon_left=True),
        back=app.go_subjects,
    )


def items(app, sid, title, entries, back):
    def here():  # العودة من العارض إلى هذه القائمة
        items(app, sid, title, entries, back)

    cards = [_entry_card(app, it, back=here) for it in entries]
    body = ft.Column(
        [header(title, back), underline(), spacer(28), ft.Column(cards, spacing=14), spacer(28)],
        scroll=ft.ScrollMode.AUTO,
        spacing=0,
    )
    app.show(screen(body, app.bottom_bar()), back=lambda: back(None))


# ---------- البحث في العناوين ----------
_DIACRITICS = re.compile("[\u064B-\u065F\u0670\u0640]")  # تشكيل + تطويل
_LETTERS = str.maketrans(
    {"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ة": "ه", "ى": "ي", "ؤ": "و", "ئ": "ي",
     "٠": "0", "١": "1", "٢": "2", "٣": "3", "٤": "4", "٥": "5", "٦": "6", "٧": "7", "٨": "8", "٩": "9"}
)


def _norm(text):
    """يوحّد الكتابة: يتجاهل التشكيل والهمزات والتاء المربوطة والأرقام الهندية وحالة الأحرف."""
    return _DIACRITICS.sub("", text or "").translate(_LETTERS).casefold()


def _match(words, *texts):
    """words: كلمات البحث بعد توحيدها. العنصر يظهر إن احتوت عناوينه كل الكلمات (بأي ترتيب)."""
    if not words:
        return True
    hay = " ".join(_norm(t) for t in texts)
    return all(w in hay for w in words)


def _highlight(text, words, size, bold, color):
    """النص مع تظليل أصفر (قلم فسفوري) على الكلمات المطابقة؛ وعند أي مشكلة يرجع نصًا عاديًا."""
    text = text or ""
    if not words or not text:
        return txt(text, size, bold, color)
    try:
        chars, idx = [], []
        for i, ch in enumerate(text):
            for c in _norm(ch):
                chars.append(c)
                idx.append(i)
        s = "".join(chars)
        marks = [False] * len(text)
        for w in words:
            start = s.find(w) if w else -1
            while start != -1:
                for k in range(start, start + len(w)):
                    marks[idx[k]] = True
                start = s.find(w, start + 1)
        if not any(marks):
            return txt(text, size, bold, color)
        runs, buf, cur = [], "", marks[0]
        for ch, m in zip(text, marks):
            if m != cur:
                runs.append((buf, cur))
                buf, cur = "", m
            buf += ch
        runs.append((buf, cur))
        spans = [
            ft.TextSpan(text=t, style=ft.TextStyle(bgcolor=MARK, color=INK) if m else None)
            for t, m in runs
        ]
        return ft.Text(
            spans=spans, size=size, color=color,
            weight=ft.FontWeight.BOLD if bold else ft.FontWeight.NORMAL,
        )
    except Exception:
        return txt(text, size, bold, color)


# ---------- دروس وملخصات: بحث + نصفان ----------
def lessons_summaries(app, sid):
    data = _data(app, sid)
    state = {"words": []}

    def make_list():
        return ft.Column(
            spacing=16,
            scroll=ft.ScrollMode.AUTO,
            expand=True,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )

    lessons_col = make_list()
    summaries_col = make_list()
    no_result = txt("لا يوجد محتوى", 13, True, "#C0392B")
    no_result.visible = False

    def doodle():
        # رسم هادئ بلا نص حين يكون النصف فارغًا
        return ft.Container(
            ft.Image(src="doodle.png", width=96, height=96, opacity=0.65),
            alignment=ft.Alignment(x=0, y=-1),
            padding=24,
        )

    def fill():
        words = state["words"]
        lessons = []
        for i, ls in enumerate(data["lessons"], 1):
            if _match(words, "درس %d" % i, ls.get("title")):
                link = _link(ls)
                lessons.append(
                    index_card(
                        "درس %d" % i,
                        subtitle=_highlight(ls.get("title"), words, 13, False, MUTED),
                        trailing=_mark(ls),
                        enabled=bool(link),
                        on_click=lambda e, ls=ls, i=i: _open(
                            app, ls, ls.get("title") or "درس %d" % i, lambda: lessons_summaries(app, sid)),
                    )
                )
        summaries = []
        for n, it in enumerate(data["summaries"]):
            if _match(words, it.get("title")):
                link = _link(it)
                summaries.append(
                    sticky(
                        _highlight(it.get("title"), words, 14, True, INK),
                        trailing=_mark(it),
                        enabled=bool(link),
                        on_click=lambda e, it=it: _open(
                            app, it, it.get("title"), lambda: lessons_summaries(app, sid)),
                        tilt=1.5 if n % 2 == 0 else -1.5,
                    )
                )
        no_result.visible = bool(words) and not lessons and not summaries
        lessons_col.controls = lessons or [doodle()]
        summaries_col.controls = summaries or [doodle()]

    field = make(
        ft.TextField,
        hint_text="ابحث هنا...",
        hint_style=ft.TextStyle(color=MUTED),
        color=INK,
        border=ft.InputBorder.NONE,
        dense=True,
        expand=True,
    )
    clear_btn = ft.Container(
        icon("close_rounded", color=MUTED, size=20),
        width=44, height=44, alignment=center(), border_radius=22, ink=True, visible=False,
    )

    def on_search(e):
        value = field.value or ""
        state["words"] = _norm(value).split()
        clear_btn.visible = bool(value)
        fill()
        app.page.update()

    def on_clear(e):
        field.value = ""
        on_search(e)

    field.on_change = on_search
    clear_btn.on_click = on_clear
    fill()

    search = ft.Container(
        ft.Column(
            [
                ft.Row(
                    [icon("search_rounded", color=BLUE, size=24), field, clear_btn],
                    spacing=8,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                no_result,
                ft.Container(height=2, bgcolor=BLUE),
            ],
            spacing=0,
        ),
        bgcolor="#FFFDF6",
        border_radius=6,
        padding=4,
    )

    def half(title, lst):
        return ft.Column(
            [
                txt(title, 22, True, BLUE, ft.TextAlign.CENTER, hand=True),
                ft.Container(height=2, bgcolor=RED),
                lst,
            ],
            spacing=8,
            expand=True,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )

    split = ft.Row(
        [
            half("دروس", lessons_col),  # اليمين (الاتجاه من اليمين إلى اليسار)
            ft.VerticalDivider(width=17, thickness=1, color=BLUE),
            half("ملخصات", summaries_col),  # اليسار
        ],
        spacing=0,
        expand=True,
        vertical_alignment=ft.CrossAxisAlignment.STRETCH,
    )

    body = ft.Column(
        [
            header("دروس وملخصات", lambda e: show(app, sid)),
            ft.Container(txt("مادة %s" % SUBJECT_NAMES.get(sid, ""), 15, False, MUTED, hand=True), height=28),
            underline(),
            spacer(28),
            search,
            spacer(28),
            split,
        ],
        spacing=0,
        expand=True,
    )
    app.show(
        screen(body, app.bottom_bar(), _ribbon(app), ribbon_left=True),
        back=lambda: show(app, sid),
    )


# ---------- الامتحانات والتمارين حسب الفترة ----------
def _group(entries):
    groups = {}
    for it in entries:
        y = catalog.entry_year(it)
        key = "none" if y is None else catalog.range_key(y)
        groups.setdefault(key, []).append(it)
    return groups


def _range_button(label, n, handler):
    on = n > 0
    lines = [txt(label, 22, True, WHITE if on else MUTED, ft.TextAlign.CENTER)]
    if on:
        lines.append(txt("%d ملف" % n, 13, False, "#DCE6FF", ft.TextAlign.CENTER))
    return ft.Container(
        ft.Column(
            lines,
            spacing=2,
            alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        height=84,
        alignment=center(),
        bgcolor=BLUE if on else "#FFFDF6",
        border=border(BLUE if on else LINE, 1.5),
        border_radius=12,
        on_click=handler if on else None,
        ink=on,
    )


def exams_years(app, sid):
    groups = _group(_data(app, sid)["exams"])
    buttons = [
        _range_button(label, len(groups.get(key, [])), lambda e, k=key: exams_of(app, sid, k))
        for key, label, _lo, _hi in EXAM_RANGES
    ]
    if groups.get("none"):
        buttons.append(
            _range_button("أخرى (بدون سنة)", len(groups["none"]), lambda e: exams_of(app, sid, "none"))
        )
    body = ft.Column(
        [
            header("امتحانات وحلول", lambda e: show(app, sid)),
            ft.Container(txt("مادة %s" % SUBJECT_NAMES.get(sid, ""), 15, False, MUTED, hand=True), height=28),
            underline(),
            spacer(28),
            ft.Column(buttons, spacing=14),
            spacer(28),
        ],
        scroll=ft.ScrollMode.AUTO,
        spacing=0,
    )
    app.show(
        screen(body, app.bottom_bar(), _ribbon(app), ribbon_left=True),
        back=lambda: show(app, sid),
    )


def exams_of(app, sid, key):
    entries = _group(_data(app, sid)["exams"]).get(key, [])
    titles = {k: label for k, label, _lo, _hi in EXAM_RANGES}
    title = titles.get(key, "امتحانات وحلول أخرى")
    items(app, sid, title, entries, lambda e: exams_years(app, sid))


def open_target(app, target):
    """يفتح قسمًا محددًا (يُستعمل عند الضغط على إشعار)."""
    sid = target.get("subject")
    section = target.get("section")
    if section == "exams":
        try:
            y = int(target.get("exam_year"))
        except (TypeError, ValueError):
            y = None
        if y is None:
            exams_years(app, sid)
        else:
            exams_of(app, sid, catalog.range_key(y))
    elif section in ("summaries", "lessons"):
        lessons_summaries(app, sid)
    else:
        show(app, sid)
