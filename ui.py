"""عناصر الواجهة المشتركة (ثيم الكرّاس). اختلافات إصدارات Flet تُعالَج هنا فقط."""
import re
import time

import flet as ft

from config import (
    BG,
    BLUE,
    CARD,
    FACEBOOK_URL,
    HAND_FONT,
    INK,
    LINE,
    MUTED,
    RED,
    RED_TEXT,
    STICKY,
    YEARS,
)

WHITE = "#FFFFFF"
MARGIN = 72  # عرض شريط هامش الدفتر على اليمين
TOPBAR_DROP = 10  # إنزال أيقونتي فيسبوك والجرس عن حافة الشاشة العليا (زِد الرقم لإنزالهما أكثر)
BAR_LIFT = 12  # رفع أيقونات الأسفل عن حافة الشاشة السفلى (زِد الرقم لرفعهما أكثر)


def center():
    return ft.Alignment(x=0, y=0)


def icon(name, color=None, size=24):
    """أيقونة بالاسم (مثل home_rounded)، تعمل مع Flet 0.2x و1.x."""
    enum = getattr(ft, "Icons", None)
    value = getattr(enum, name.upper(), None) if enum is not None else None
    return ft.Icon(value or name.lower(), color=color, size=size)


def img_icon(src, size=32):
    """أيقونة من صورة داخل مجلد assets (مثل home.png)."""
    fit = ft.BoxFit.CONTAIN if hasattr(ft, "BoxFit") else ft.ImageFit.CONTAIN
    return ft.Image(src=src, width=size, height=size, fit=fit)


def border(color=LINE, width=1):
    cls = getattr(ft, "Border", None)
    if cls is not None and hasattr(cls, "all"):
        return cls.all(width=width, color=color)
    return ft.border.all(width, color)  # الإصدارات القديمة


def make(cls, **kw):
    """ينشئ عنصرًا (مثل ft.TextField). وإن لم يدعم إصدارك أحد المعاملات نتجاهله ونكمل
    بدل أن ينهار التطبيق بـ TypeError؛ ويُطبع اسم المعامل المتجاهَل في الطرفية لتعرفه."""
    for _ in range(len(kw) + 1):
        try:
            return cls(**kw)
        except TypeError as e:
            m = re.search(r"unexpected keyword argument '(\w+)'", str(e))
            if not m or m.group(1) not in kw:
                raise
            print("[ui] %s: ignoring unsupported option %r" % (cls.__name__, m.group(1)))
            kw.pop(m.group(1))
    return cls(**kw)


def spacer(h=12):
    return ft.Container(height=h)


def txt(value, size=16, bold=False, color=INK, align=None, hand=False):
    return ft.Text(
        value,
        size=size,
        color=color,
        text_align=align,
        weight=ft.FontWeight.BOLD if bold else ft.FontWeight.NORMAL,
        font_family=HAND_FONT if (hand and HAND_FONT) else None,
    )


def padded(control, pad=20):
    """هوامش أفقية بدون استعمال padding المعقّد."""
    return ft.Row(
        [ft.Container(width=pad), ft.Container(control, expand=True), ft.Container(width=pad)],
        spacing=0,
    )


# ---------- زخارف اختيارية: إن لم يدعمها إصدارك نتجاهلها بلا أي خطأ ----------
def _shadow():
    try:
        return ft.BoxShadow(blur_radius=0, offset=ft.Offset(3, 4), color="#2A1F3FA8")
    except Exception:
        return None


def shadow():
    return _shadow()


def tilt(deg):
    return _tilt(deg)


def _tilt(deg):
    try:
        return ft.Rotate(angle=deg * 3.14159265 / 180)
    except Exception:
        return None


# ---------- البطاقات ----------
def card(title, subtitle=None, trailing=None, on_click=None, enabled=True, bg=CARD, fg=INK):
    color = fg if enabled else MUTED
    texts = [txt(title, 18, True, color)]
    if subtitle:
        texts.append(txt(subtitle, 13, False, MUTED))
    row = [ft.Column(texts, spacing=2, expand=True)]
    if trailing is not None:
        row.append(trailing)
    elif not enabled:
        row.append(txt("قريبًا", 12, True, MUTED))
    plain = bg in (WHITE, CARD)
    return ft.Container(
        content=ft.Row(row, vertical_alignment=ft.CrossAxisAlignment.CENTER),
        bgcolor=bg,
        border=border(BLUE if plain else bg, 1.5),
        border_radius=10,
        padding=16,
        on_click=on_click if enabled else None,
        ink=enabled,
        shadow=_shadow() if plain else None,
    )


def subject_card(name, color, on_click=None, tilt=0):
    """بطاقة مادة: شريط ملوّن على اليمين كفاصل الدفتر."""
    row = ft.Row(
        [
            ft.Container(width=9, bgcolor=color),
            ft.Container(width=12),
            ft.Column([txt(name, 19, True, INK)], alignment=ft.MainAxisAlignment.CENTER, expand=True),
            icon("chevron_left_rounded", color=BLUE),
            ft.Container(width=12),
        ],
        spacing=0,
        vertical_alignment=ft.CrossAxisAlignment.STRETCH,
    )
    return ft.Container(
        row,
        height=56,
        bgcolor=CARD,
        border=border(BLUE, 1.5),
        border_radius=10,
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        on_click=on_click,
        ink=True,
        shadow=_shadow(),
        rotate=_tilt(tilt) if tilt else None,
    )


def index_card(title, subtitle=None, trailing=None, on_click=None, enabled=True):
    """بطاقة فهرسة بيضاء بخط أحمر علوي (للدروس). subtitle نص أو عنصر (للتظليل)."""
    if isinstance(subtitle, str):
        subtitle = txt(subtitle, 13, False, MUTED)
    texts = [txt(title, 17, True, INK if enabled else MUTED)]
    if subtitle is not None:
        texts.append(subtitle)
    row = [ft.Column(texts, spacing=2, expand=True)]
    if trailing is not None:
        row.append(trailing)
    body = ft.Column(
        [
            ft.Container(height=3, bgcolor=RED),
            ft.Container(ft.Row(row, vertical_alignment=ft.CrossAxisAlignment.CENTER), padding=10),
        ],
        spacing=0,
    )
    return ft.Container(
        body,
        bgcolor=WHITE,
        border=border(LINE, 1),
        border_radius=4,
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        on_click=on_click if enabled else None,
        ink=enabled,
        shadow=_shadow(),
    )


def sticky(title, trailing=None, on_click=None, enabled=True, tilt=0):
    """ورقة لاصقة صفراء بشريط لاصق (للملخصات). title نص أو عنصر."""
    if isinstance(title, str):
        title = txt(title, 14, True, INK if enabled else MUTED)
    row = [ft.Container(title, expand=True)]
    if trailing is not None:
        row.append(trailing)
    note = ft.Container(
        ft.Row(row, vertical_alignment=ft.CrossAxisAlignment.CENTER),
        bgcolor=STICKY,
        border_radius=2,
        padding=14,
        on_click=on_click if enabled else None,
        ink=enabled,
        rotate=_tilt(tilt) if tilt else None,
    )
    tape = ft.Container(
        ft.Container(width=36, height=12, bgcolor="#8CD9534F"),
        left=0,
        right=0,
        top=2,
        alignment=ft.Alignment(x=0, y=-1),
    )
    return ft.Stack([note, tape])


# ---------- العنوان والزخارف ----------
def underline():
    """خطان أحمران مزدوجان بقلم رصاص ملقى في نهايتهما."""
    return ft.Stack(
        [
            ft.Container(width=210, height=2, bgcolor=RED, right=0, top=5),
            ft.Container(width=210, height=2, bgcolor=RED, right=0, top=10),
            ft.Image(src="pencil.png", width=62, height=20, right=206, top=3),
        ],
        width=272,
        height=28,
    )


def title_block(title, lines=None, size=40, after=None, on_long_press=None):
    """سطور بخط اليد فوق العنوان (التاريخ...) ثم العنوان ثم الخطان المزدوجان ثم سطور تحتهما.
    كلها على شبكة 28. الضغط الطويل على العنوان يفتح تعديل الاسم."""
    parts = []
    for i, line in enumerate(lines or []):
        parts.append(ft.Container(txt(line, 17 if i == 0 else 15, False, MUTED, hand=True), height=28))
    parts.append(
        ft.Container(
            txt(title, size, True, BLUE, hand=True),
            height=56,
            alignment=center(),
            on_long_press=on_long_press,
        )
    )
    parts.append(underline())
    for i, line in enumerate(after or []):
        parts.append(ft.Container(txt(line, 17 if i == 0 else 15, False, MUTED, hand=True), height=28))
    return ft.Column(parts, spacing=0)


def teacher_note(app, on_click=None):
    """ملاحظة المعلّم بالحبر الأحمر، وتحتها سهم منحنٍ ينزل نحو زر «اسأل المعلم»."""
    try:
        width = float(getattr(app.page, "width", None) or 390)
    except Exception:
        width = 390.0
    left_gap = max(0, int(width / 4 - 20 - 40))
    note = ft.Container(
        ft.Column(
            [
                txt("عندك سؤال؟ لا تتردّد،", 19, True, RED_TEXT, hand=True),
                txt("المعلم ينتظرك.", 19, True, RED_TEXT, hand=True),
            ],
            spacing=0,
        ),
        rotate=_tilt(-1.5),
    )
    arrow = ft.Image(src="arrow.png", width=80, height=96)
    row = ft.Row(
        [
            ft.Container(note, expand=True, alignment=ft.Alignment(x=-1, y=-1)),
            ft.Container(width=4),
            arrow,
            ft.Container(width=left_gap),
        ],
        spacing=0,
        vertical_alignment=ft.CrossAxisAlignment.START,
    )
    return ft.Container(row, on_click=on_click)


def chip(text, on_click=None):
    return ft.Container(
        txt(text, 13, True, BLUE),
        bgcolor="#E8F0FF",
        border_radius=14,
        padding=8,
        on_click=on_click,
    )


def _ribbon_image(tint):
    if tint:
        try:
            return ft.Image(
                src="ribbon.png",
                width=76,
                height=84,
                color=tint,
                color_blend_mode=ft.BlendMode.SRC_IN,
            )
        except Exception:
            pass
    return ft.Image(src="ribbon.png", width=76, height=84)


def ribbon(app, on_click=None):
    """شريط إشارة أحمر يحمل الصف الدراسي."""
    name = YEARS.get(app.year)
    if not name:
        return None
    parts = name.split(" ", 1)
    l1, l2 = parts[0], (parts[1] if len(parts) > 1 else "")
    return ft.Container(
        ft.Stack(
            [
                _ribbon_image(getattr(app, "cover_color", None)),
                ft.Container(
                    ft.Column(
                        [
                            txt(l1, 13, True, WHITE, ft.TextAlign.CENTER),
                            txt(l2, 13, True, WHITE, ft.TextAlign.CENTER),
                        ],
                        spacing=0,
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    left=0,
                    right=0,
                    top=14,
                ),
            ],
            width=76,
            height=84,
        ),
        on_click=on_click,
    )


def header(title, on_back=None, right=None):
    items = []
    if on_back is not None:
        items.append(
            ft.Container(
                icon("arrow_forward_rounded", color=INK),
                on_click=on_back,
                padding=10,
                border_radius=22,
                ink=True,
            )
        )
    items.append(ft.Container(txt(title, 30, True, BLUE, hand=True), expand=True))
    if right is not None:
        items.append(right)
    return ft.Row(items, vertical_alignment=ft.CrossAxisAlignment.CENTER)


def _teacher_icon():
    """صورة المعلم (assets/teacher.png)؛ وإن تعذّر عرضها نستعمل أيقونة عادية."""
    try:
        return ft.Image(src="teacher.png", width=40, height=40)
    except Exception:
        return icon("chat_bubble_outline_rounded", color=BLUE, size=24)


KIDS_LABEL = "براعم"
KIDS_SIZE = 100  # حجم صورة براعم في الأسفل


class KidsCard:
    """بطاقة براعم: صورة بإطارها الأزرق تتحرك بخفة مع نجوم تلمع، وقفزة عند اللمس."""

    STARS = ((0.03, 0.05), (0.78, 0.10), (0.05, 0.70), (0.80, 0.74))

    def __init__(self, on_tap=None, updater=None, size=KIDS_SIZE):
        self.on_tap = on_tap
        self.updater = updater
        self.size = size
        ease = ft.AnimationCurve.EASE_IN_OUT
        fit = ft.BoxFit.CONTAIN if hasattr(ft, "BoxFit") else ft.ImageFit.CONTAIN
        img = ft.Image(src="kids.png", width=size, height=size, fit=fit)
        self.stars = [
            make(
                ft.Container,
                content=icon("star_rounded", color="#FFD54A", size=11),
                left=int(size * fx),
                top=int(size * fy),
                opacity=0.3,
                animate_opacity=ft.Animation(700, ease),
            )
            for fx, fy in self.STARS
        ]
        self.body = make(
            ft.Container,
            content=ft.Stack([img, *self.stars], width=size, height=size),
            width=size,
            height=size,
            offset=ft.Offset(x=0, y=0),
            scale=1,
            rotate=tilt(0),
            animate_offset=ft.Animation(1100, ease),
            animate_scale=ft.Animation(1100, ease),
            animate_rotation=ft.Animation(1100, ease),
        )
        self.control = ft.Container(self.body, on_click=self._click, border_radius=18)

    def _click(self, e=None):
        if self.on_tap:
            self.on_tap(self)

    def _update(self):
        try:
            self.control.update()
        except Exception:
            if self.updater:
                try:
                    self.updater()
                except Exception:
                    pass

    def tick(self, n):
        """نبضة حركة واحدة: تتبدّل بين وضعين فيبدو الطفو والتنفّس متصلين."""
        up = n % 2 == 0
        self.body.offset = ft.Offset(x=0, y=-0.045 if up else 0.0)
        self.body.scale = 1.04 if up else 1.0
        self.body.rotate = tilt((1.6, 0, -1.6, 0)[n % 4])
        for i, star in enumerate(self.stars):
            star.opacity = 1.0 if (n + i) % 3 == 0 else 0.25
        self._update()

    def pop(self, sleep=time.sleep):
        """قفزة عند اللمس: تنكمش ثم تتضخم ثم تعود."""
        for value, wait in ((0.88, 0.14), (1.12, 0.16), (1.0, 0.0)):
            self.body.scale = value
            self._update()
            if wait:
                sleep(wait)


def bottom_bar(on_home, on_ask, middle=None, on_middle=None):
    """الأيقونات السفلية: الرئيسية يمينًا واسأل المعلم يسارًا وبراعم في المنتصف."""

    def item(leading, label, cb):
        return ft.Container(
            ft.Column(
                [leading, txt(label, 12, True, BLUE)],
                spacing=2,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            on_click=cb,
            ink=True,
            padding=4,
            border_radius=14,
        )

    cells = [item(img_icon("home.png", 34), "الرئيسية", on_home)]
    if middle is not None:
        if getattr(middle, "on_click", None) is not None or on_middle is None:
            cells.append(
                ft.Column(
                    [middle, txt(KIDS_LABEL, 12, True, BLUE)],
                    spacing=2,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                )
            )
        else:
            cells.append(item(middle, KIDS_LABEL, on_middle))
    cells.append(item(_teacher_icon(), "اسأل المعلم", on_ask))

    row = ft.Row(
        cells,
        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        vertical_alignment=ft.CrossAxisAlignment.END,
        spacing=0,
    )

    return ft.Column(
        [
            ft.Row(
                [
                    ft.Container(width=MARGIN),
                    ft.Container(row, expand=True),
                    ft.Container(width=20),
                ],
                spacing=0,
            ),
            spacer(BAR_LIFT),
        ],
        spacing=0,
    )
# ---------- الشاشة: ورق الدفتر + هامش أحمر مزدوج ----------
def _paper_layer():
    """خلفية مربعات السيييس: صورة صغيرة 28×28 تتكرر (أخف من التدرجات على الهواتف المتواضعة)."""
    pos = dict(left=0, right=0, top=0, bottom=0, bgcolor=BG)
    tries = (
        lambda: {"image": ft.DecorationImage(src="paper.png", repeat=ft.ImageRepeat.REPEAT)},
        lambda: {"image_src": "paper.png", "image_repeat": ft.ImageRepeat.REPEAT},
    )
    for extra in tries:
        try:
            return ft.Container(**pos, **extra())
        except Exception:
            continue
    return ft.Container(**pos)  # بلا مربعات: ورق سادة


def screen(body, bar=None, ribbon_control=None, ribbon_left=False):
    layers = [
        _paper_layer(),
        ft.Container(width=2, bgcolor=RED, right=50, top=0, bottom=0),
        ft.Container(width=2, bgcolor=RED, right=56, top=0, bottom=0),
    ]
    if bar is not None:
        content_col = ft.Column(
            [
                spacer(28),
                ft.Row(
                    [ft.Container(width=MARGIN), ft.Container(body, expand=True), ft.Container(width=20)],
                    spacing=0,
                    expand=True,
                    vertical_alignment=ft.CrossAxisAlignment.STRETCH,
                ),
                bar,
            ],
            spacing=0,
            expand=True,
        )
    else:
        content_col = ft.Column(
            [
                spacer(28),
                ft.Row(
                    [ft.Container(width=MARGIN), ft.Container(body, expand=True), ft.Container(width=20)],
                    spacing=0,
                    expand=True,
                    vertical_alignment=ft.CrossAxisAlignment.STRETCH,
                ),
            ],
            spacing=0,
            expand=True,
        )
    layers.append(ft.Container(content_col, left=0, right=0, top=0, bottom=0))

    if ribbon_control is not None:
        if ribbon_left:
            layers.append(ft.Container(ribbon_control, left=20, top=0))
        else:
            layers.append(
                ft.Container(
                    ribbon_control,
                    left=0,
                    right=0,
                    top=0,
                    alignment=ft.Alignment(x=0, y=-1),
                )
            )
    return ft.Container(ft.Stack(layers, expand=True), bgcolor=BG, expand=True)


def topbar(app):
    """شريط علوي: فيسبوك على اليمين، والجرس (الإشعارات) على اليسار."""
    count = app.unread_count()
    bell_parts = [ft.Container(img_icon("bell.png", 34), left=5, top=7)]
    if count:
        label = str(count) if count < 10 else "9+"
        bell_parts.append(
            ft.Container(
                txt(label, 10, True, WHITE, ft.TextAlign.CENTER),
                width=18,
                height=18,
                border_radius=9,
                bgcolor="#E53935",
                alignment=center(),
                left=2,
                top=2,
            )
        )
    bell = ft.Container(
        ft.Stack(bell_parts, width=44, height=44),
        on_click=app.go_notifications,
        ink=True,
        border_radius=22,
    )
    if FACEBOOK_URL:
        fb = ft.Container(
            icon("facebook", color="#1877F2", size=30),
            padding=7,
            border_radius=22,
            ink=True,
            on_click=lambda e: app.open_url(FACEBOOK_URL),
        )
    else:
        fb = ft.Container(width=44, height=44)
    row = ft.Row([fb, ft.Container(expand=True), bell], vertical_alignment=ft.CrossAxisAlignment.CENTER)
    return ft.Column([spacer(TOPBAR_DROP), row], spacing=0)
