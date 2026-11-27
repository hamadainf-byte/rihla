"""غلاف الدفتر: يكتب التلميذ اسمه على الملصق ويختار لون غلافه. كل شيء يُحفظ على هاتفه فقط.

- أول تشغيل: «ليس الآن» يتخطى بكرامة (تبقى التحية بلا اسم).
- تعديل لاحق: ضغطة طويلة على التحية في شاشة المواد.
"""
import flet as ft

import storage
from config import BLUE, CARD, COVER_COLORS, GOLD, GOLD_DARK, HAND_FONT, MUTED, YEARS
from ui import border, center, make, shadow, spacer, tilt, txt

WHITE = "#FFFFFF"
SOFT_WHITE = "#E6FFFFFF"
MAX_NAME = 18  # أقصى طول للاسم (نقصّه بأنفسنا بدل max_length)


def _dots(color):
    """نسيج الغلاف: نقاط بيضاء خافتة تتكرر (أخف من أي تدرج على الهواتف المتواضعة)."""
    pos = dict(left=0, right=0, top=0, bottom=0)
    tries = (
        lambda: {"image": ft.DecorationImage(src="cover_dots.png", repeat=ft.ImageRepeat.REPEAT)},
        lambda: {"image_src": "cover_dots.png", "image_repeat": ft.ImageRepeat.REPEAT},
    )
    for extra in tries:
        try:
            return ft.Container(**pos, **extra())
        except Exception:
            continue
    return ft.Container(**pos)


def show(app, edit=False):
    saved = app.cover_color
    state = {"color": saved if saved else COVER_COLORS[0][0]}

    # ---------- الاسم ----------
    hand = dict(font_family=HAND_FONT) if HAND_FONT else {}
    # بلا max_length: عدّاد الحروف تغيّر اسمه في Flet 1.x (counter_text لم يعد موجودًا)،
    # فنقصّ الاسم بأنفسنا عند MAX_NAME في refresh. make تتجاهل أي معامل آخر لا يدعمه إصدارك.
    field = make(
        ft.TextField,
        value=app.name if edit else "",
        hint_text="اكتب اسمك هنا",
        hint_style=ft.TextStyle(size=22, color="#8A97B8", **hand),
        text_style=ft.TextStyle(size=28, weight=ft.FontWeight.BOLD, color=BLUE, **hand),
        border=ft.InputBorder.UNDERLINE,
        border_color="#8A97B8",
        focused_border_color=BLUE,
        dense=True,
        expand=True,
    )

    year_name = YEARS.get(app.year) if edit else None
    class_text = year_name or "تختاره في الخطوة التالية"

    label = ft.Container(
        ft.Column(
            [
                ft.Container(txt("دفتر المذاكرة", 22, True, BLUE, ft.TextAlign.CENTER, hand=True), alignment=center()),
                spacer(8),
                ft.Row(
                    [txt("الاسم:", 15, True), field],
                    spacing=8,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                spacer(10),
                ft.Row(
                    [
                        txt("القسم:", 15, True),
                        ft.Column(
                            [txt(class_text, 13 if not year_name else 17, bool(year_name), BLUE if year_name else MUTED), ft.Container(height=2, bgcolor="#C9D3E8")],
                            spacing=2,
                            expand=True,
                        ),
                    ],
                    spacing=8,
                    vertical_alignment=ft.CrossAxisAlignment.END,
                ),
            ],
            spacing=0,
        ),
        bgcolor=CARD,
        border_radius=6,
        padding=20,
        border=border(BLUE, 2),
        shadow=shadow(),
        rotate=tilt(-1),
    )

    # ---------- الغلاف واللون ----------
    bg = ft.Container(left=0, right=0, top=0, bottom=0, bgcolor=state["color"])
    swatches = ft.Row(alignment=ft.MainAxisAlignment.CENTER, spacing=16)

    def render_swatches():
        swatches.controls = [
            ft.Container(
                width=32,
                height=32,
                border_radius=16,
                bgcolor=c,
                border=border(GOLD, 3) if c == state["color"] else border("#80FFFFFF", 1.5),
                on_click=lambda e, c=c: pick(c),
                tooltip=desc,
            )
            for c, desc in COVER_COLORS
        ]

    def pick(c):
        state["color"] = c
        bg.bgcolor = c
        render_swatches()
        app.page.update()

    render_swatches()

    # ---------- الأزرار ----------
    primary = ft.Container(
        txt("تم" if edit else "افتح الدفتر", 18, True, "#3A2A00", ft.TextAlign.CENTER),
        width=250,
        height=52,
        border_radius=26,
        bgcolor=GOLD,
        alignment=center(),
        shadow=shadow(),
    )

    def finish(e=None):
        name = (field.value or "").strip()[:MAX_NAME]
        first = not storage.get("cover_done")
        app.save_identity(name, state["color"], first_run=first)
        if edit:
            app.go_subjects()
        else:
            app.start()

    def skip(e=None):
        if edit:
            app.go_subjects()
            return
        # تخطٍّ بكرامة: لا اسم، ولا يظهر الغلاف مرة أخرى (يمكنه كتابة اسمه لاحقًا)
        app.save_identity("", state["color"], first_run=False)
        app.start()

    def refresh(e=None):
        value = field.value or ""
        if len(value) > MAX_NAME:
            field.value = value = value[:MAX_NAME]
        ready = bool(value.strip())
        primary.opacity = 1 if ready else 0.5
        primary.on_click = finish if ready else None
        app.page.update()

    field.on_change = refresh
    field.on_submit = lambda e: finish() if (field.value or "").strip() else None
    primary.opacity = 1 if (field.value or "").strip() else 0.5
    primary.on_click = finish if (field.value or "").strip() else None

    ghost = ft.Container(
        txt("إلغاء" if edit else "ليس الآن", 14, False, SOFT_WHITE, ft.TextAlign.CENTER),
        height=48,
        padding=14,
        alignment=center(),
        on_click=skip,
        ink=True,
    )

    # ---------- التركيب ----------
    gold_rule = ft.Column(
        [ft.Container(height=1.5, bgcolor=GOLD_DARK), ft.Container(height=2), ft.Container(height=1.5, bgcolor=GOLD_DARK)],
        spacing=0,
        width=150,
    )
    content = ft.Column(
        [
            spacer(64),
            txt("رحلة التعلّم", 46, True, GOLD, ft.TextAlign.CENTER, hand=True),
            gold_rule,
            spacer(48),
            ft.Row([ft.Container(width=30), ft.Container(label, expand=True), ft.Container(width=30)], spacing=0),
            spacer(22),
            txt("هذا هو دفترك، غيّر ما شئت." if edit else "اكتب اسمك كما تكتبه على دفترك.", 16, False, WHITE, ft.TextAlign.CENTER),
            spacer(4),
            txt("يبقى اسمك على هاتفك فقط.", 13, False, SOFT_WHITE, ft.TextAlign.CENTER),
            spacer(26),
            txt("لون الغلاف", 13, False, SOFT_WHITE, ft.TextAlign.CENTER),
            spacer(10),
            swatches,
            spacer(36),
            primary,
            ghost,
            spacer(36),
        ],
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        scroll=ft.ScrollMode.AUTO,
        spacing=0,
    )
    spine = ft.Container(width=28, bgcolor="#40000000", right=0, top=0, bottom=0)
    staples = [
        ft.Container(width=12, height=4, border_radius=1, bgcolor="#C8C8C8", right=7, top=t)
        for t in (150, 250, 610, 710)
    ]
    layers = [bg, _dots(state["color"]), spine, *staples, ft.Container(content, left=0, right=28, top=0, bottom=0)]
    app.show(
        ft.Container(ft.Stack(layers, expand=True), expand=True, bgcolor=state["color"]),
        back=app.go_subjects if edit else None,
    )
