"""شاشة البداية (مع الموسيقى): العنوان يُكتب بخط ذهبي مضيء ثم يمتلئ بالذهب، ثم زر "ابدأ".

يحاكي تصور splash_final.html:
  إضاءة ← خط مضيء (سطر بسطر) ← امتلاء بالذهب ← لمعة ← خط تحته ← زر بشريط تجهيز.
- زر "ابدأ" يبقى "جارٍ التجهيز…" ولا يستجيب حتى يجهز التطبيق (app.ready).
- بعد أول تشغيل تظهر نسخة مختصرة بلا صوت، إلا إذا جعلت ALWAYS_FULL = True.
- الموسيقى: assets/intro.wav عبر حزمة flet-audio (pip install flet-audio).
  إن لم تكن الحزمة مثبتة يعمل التطبيق بلا صوت. وفي Chrome يمنع المتصفح التشغيل
  التلقائي، فالمس الشاشة مرة لسماع الصوت؛ أما على الهاتف بعد البناء فيعمل تلقائيًا.
"""
import time

import flet as ft

import storage
from app import spawn

# للاختبار: True يعرض المشهد الكامل في كل مرة. اجعلها False قبل إصدار التطبيق.
ALWAYS_FULL = False 
MAX_WAIT = 12  # أقصى انتظار لجاهزية التطبيق بعد انتهاء الحركة (ثوانٍ)

DEEP, ROYAL = "#06185A", "#0B2A8F"
GOLD, ORANGE, HI = "#FFB800", "#FF8A00", "#FFE08A"
INK = "#1A1200"
TITLE = ("جاهز لرفع", "مستواك")
SIZE = 46
TITLE_H = 176  # ارتفاع منطقة العنوان: خطوط العربية على أندرويد أعلى من المتوقع، والارتفاع الضيق كان يقصّ الأسطر


def _anim(ms, curve=None):
    return ft.Animation(ms, curve or ft.AnimationCurve.EASE_OUT)


def _al(x, y):
    return ft.Alignment(x=x, y=y)


def _grad(colors, begin=(-1, 0), end=(1, 0)):
    return ft.LinearGradient(begin=_al(*begin), end=_al(*end), colors=colors)


def _safe(builder):
    """عناصر تجميلية: إن لم يدعمها إصدارك نتجاهلها بدل أن يتعطل التطبيق."""
    try:
        return builder()
    except Exception:
        return None


def _make_audio():
    """الموسيقى عبر flet-audio (Flet 1.x). بدون الحزمة يعمل التطبيق بلا صوت."""
    try:
        import flet_audio as fta

        return fta.Audio(src="intro.wav", autoplay=False, volume=1.0)
    except Exception:
        return None


def _wrap(text_control, slide):
    return ft.Container(
        text_control,
        alignment=_al(0, 0),
        opacity=0,
        offset=ft.Offset(x=0.25 if slide else 0, y=0),  # الخط المضيء يدخل من اليمين
        animate_opacity=_anim(700),
        animate_offset=_anim(700),
    )


def _outline_line(text):
    """السطر «المضيء» الذي يدخل أولًا: ذهبي شفاف بنفس خط وحجم السطر المعبّأ ليتطابقا تمامًا عند الامتلاء.
    (لا نستعمل حدودًا مفرغة Paint stroke: الحروف العربية المتصلة تتداخل خطوطها فيظهر الرسم متقطعًا.)"""
    return _wrap(
        ft.Text(
            text, size=SIZE, weight=ft.FontWeight.BOLD, color="#99FFE08A",
            text_align=ft.TextAlign.CENTER,
        ),
        slide=True,
    )


def _fill_line(text):
    return _wrap(
        ft.Text(
            text, size=SIZE, weight=ft.FontWeight.BOLD, color=GOLD,
            text_align=ft.TextAlign.CENTER,
        ),
        slide=False,
    )


def _column(lines):
    return ft.Container(
        ft.Column(lines, spacing=0, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
        left=0,
        right=0,
        top=0,
    )


def _dust():
    """غبار ذهبي يطفو ببطء في الخلفية."""
    spots = [(30, 300), (110, 220), (190, 380), (270, 160), (60, 140), (240, 280), (150, 430), (300, 360)]
    out = []
    for x, y in spots:
        c = _safe(
            lambda x=x, y=y: ft.Container(
                width=3, height=3, border_radius=2, bgcolor="#99FFD54A", left=x, top=y,
                opacity=0, animate_opacity=_anim(1500),
                offset=ft.Offset(x=0, y=0),
                animate_offset=_anim(7000, ft.AnimationCurve.LINEAR),
            )
        )
        if c is not None:
            out.append(c)
    return out


def show(app):
    page = app.page
    first_run = ALWAYS_FULL or not storage.get("intro_seen", False)
    state = {"skip": False, "left": False}

    # ---------- الصوت (أول تشغيل / المشهد الكامل فقط) ----------
    audio = _make_audio() if first_run else None

    def start_audio(e=None):
        if audio is None or state.get("sound"):
            return
        state["sound"] = True
        h = state.get("hint")
        if h is not None:
            h.visible = False
            try:
                page.update()
            except Exception:
                pass
        try:
            page.run_task(audio.play)
        except Exception:
            pass

    def stop_audio():
        if audio is None or not state.get("sound"):
            return
        try:
            page.run_task(audio.release)
        except Exception:
            pass

    # ---------- العنوان ----------
    outline_lines = [_outline_line(s) for s in TITLE]
    fill_lines = [_fill_line(s) for s in TITLE]
    try:
        title_w = max(260, min(340, int(float(getattr(page, "width", None) or 390)) - 24))
    except Exception:
        title_w = 340
    sweep = _safe(
        lambda: ft.Container(
            width=70,
            height=TITLE_H,
            left=-90,
            top=0,
            animate_position=_anim(1100, ft.AnimationCurve.EASE_IN_OUT),
            gradient=_grad(["#00FFFFFF", "#88FFFFFF", "#00FFFFFF"]),
        )
    )
    title_children = [_column(outline_lines), _column(fill_lines)]
    if sweep is not None:
        title_children.append(sweep)
    title = ft.Container(
        ft.Stack(title_children, clip_behavior=ft.ClipBehavior.HARD_EDGE),
        width=title_w,
        height=TITLE_H,
    )

    underline = ft.Container(
        width=0,
        height=3,
        border_radius=2,
        animate=_anim(700),
        gradient=_grad(["#00FFB800", GOLD, HI, GOLD, "#00FFB800"]),
    )

    # ---------- الزر ----------
    p1 = ft.Text(
        "جارٍ التجهيز…", size=17, weight=ft.FontWeight.BOLD, color=INK,
        opacity=1, animate_opacity=_anim(300),
    )
    p2 = ft.Text(
        "ابدأ", size=21, weight=ft.FontWeight.BOLD, color=INK,
        opacity=0, animate_opacity=_anim(400),
    )
    bar = ft.Container(
        height=3, width=0, left=0, bottom=0, bgcolor="#731A1200",
        animate=_anim(1300, ft.AnimationCurve.EASE_IN_OUT),
    )
    shine_band = _safe(
        lambda: ft.Container(
            width=50, height=60, left=-70, top=0,
            gradient=_grad(["#00FFFFFF", "#99FFFFFF", "#00FFFFFF"]),
        )
    )
    pill_children = [
        ft.Container(p1, alignment=_al(0, 0), left=0, right=0, top=0, bottom=0),
        ft.Container(p2, alignment=_al(0, 0), left=0, right=0, top=0, bottom=0),
        bar,
    ]
    if shine_band is not None:
        pill_children.append(shine_band)
    pill = ft.Container(
        ft.Stack(pill_children, clip_behavior=ft.ClipBehavior.HARD_EDGE),
        width=240,
        height=52,
        border_radius=26,
        gradient=_grad([HI, GOLD, ORANGE]),
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        opacity=0,
        animate_opacity=_anim(600),
        scale=1,
        animate_scale=_anim(900),
        shadow=ft.BoxShadow(spread_radius=0, blur_radius=24, color="#66FF8A00"),
    )

    # ---------- الخلفية ----------
    base = ft.Container(
        left=0, right=0, top=0, bottom=0,
        gradient=_grad([ROYAL, DEEP], (0.3, -1), (-0.3, 1)),
    )
    bloom = _safe(
        lambda: ft.Container(
            left=0, right=0, top=0, bottom=0, opacity=0, animate_opacity=_anim(1400),
            gradient=ft.RadialGradient(
                center=_al(0.8, -0.95), radius=0.95, colors=["#A05082FF", "#00509BFF"]
            ),
        )
    )
    dust = _dust()

    def do_skip(e=None):
        state["skip"] = True
        stop_audio()

    skip = ft.Container(
        ft.Text("تخطي", size=14, weight=ft.FontWeight.BOLD, color="#C9D6FF"),
        left=12, top=44, padding=10, on_click=do_skip, visible=first_run,
    )

    # في المتصفح (flet run --web) يمنع Chrome الصوت حتى يلمس المستخدم الصفحة
    web_mode = bool(getattr(page, "web", False)) and audio is not None
    hint = ft.Container(
        ft.Text("المس الشاشة لتشغيل الصوت", size=13, color="#C9D6FF", text_align=ft.TextAlign.CENTER),
        left=0, right=0, bottom=28, alignment=_al(0, 0), visible=web_mode, on_click=start_audio,
    )
    state["hint"] = hint

    content = ft.Container(
        ft.Column(
            [
                ft.Container(expand=27),
                title,
                ft.Container(height=14),
                ft.Row([underline], alignment=ft.MainAxisAlignment.CENTER),
                ft.Container(expand=14),
                ft.Row([pill], alignment=ft.MainAxisAlignment.CENTER),
                ft.Container(expand=40),
            ],
            spacing=0,
            expand=True,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        left=0, right=0, top=0, bottom=0,
        bgcolor="#01000000",  # شبه شفاف ليلتقط اللمس في كل الشاشة
        on_click=start_audio if web_mode else None,
    )

    layers = [base]
    if bloom is not None:
        layers.append(bloom)
    layers += dust
    layers += [content, skip, hint]
    screen = ft.Container(ft.Stack(layers, expand=True), expand=True, bgcolor=DEEP)

    # ---------- منطق التشغيل ----------
    def up():
        try:
            page.update()
        except Exception:
            pass

    def go(e=None):
        if state["left"]:
            return
        state["left"] = True
        stop_audio()
        app.start()

    def reveal(items):
        for c in items:
            c.opacity = 1
            c.offset = ft.Offset(x=0, y=0)

    def set_bloom():
        if bloom is not None:
            bloom.opacity = 1

    def start_dust():
        for c in dust:
            c.opacity = 0.8
            c.offset = ft.Offset(x=0, y=-30)

    def do_sweep():
        if sweep is not None:
            sweep.left = title_w + 20

    first = [
        (0.1, set_bloom),
        (0.5, start_dust),
        (1.0, lambda: reveal(outline_lines[:1])),
        (1.8, lambda: reveal(outline_lines[1:])),
        (2.8, lambda: reveal(fill_lines)),
        (3.1, do_sweep),
        (3.8, lambda: setattr(underline, "width", 170)),
        (4.6, lambda: setattr(pill, "opacity", 1)),
        (4.9, lambda: setattr(bar, "width", 240)),
    ]
    quick = [
        (0.1, set_bloom),
        (0.2, lambda: (reveal(outline_lines), reveal(fill_lines))),
        (0.7, lambda: setattr(underline, "width", 170)),
        (0.9, lambda: setattr(pill, "opacity", 1)),
        (1.0, lambda: setattr(bar, "width", 240)),
    ]

    def finish_instantly():
        set_bloom()
        start_dust()
        reveal(outline_lines + fill_lines)
        underline.width = 170
        pill.opacity = 1
        bar.width = 240
        up()
        time.sleep(0.4)

    def wait_ready():
        """الجاهزية: ننتظر انتهاء جلب المحتوى (app.ready) بحد أقصى MAX_WAIT."""
        ev = getattr(app, "ready", None)
        waited = 0.0
        while ev is not None and not ev.is_set() and waited < MAX_WAIT and not state["left"]:
            time.sleep(0.1)
            waited += 0.1

    def shine():
        if shine_band is None:
            return
        shine_band.animate_position = None
        shine_band.left = -70
        up()
        time.sleep(0.05)
        shine_band.animate_position = _anim(900, ft.AnimationCurve.EASE_IN_OUT)
        shine_band.left = 260
        up()

    def become_ready():
        storage.put("intro_seen", True)
        p1.opacity = 0
        p2.opacity = 1
        pill.on_click = go  # الزر لا يعمل قبل هذه اللحظة
        up()
        n = 0
        while not state["left"]:
            pill.scale = 1.04 if n % 2 == 0 else 1.0
            up()
            if n % 3 == 0:
                shine()
            n += 1
            time.sleep(0.9)

    def play():
        try:
            t0 = time.time()
            if not web_mode:
                start_audio()

            def at(when):
                while time.time() - t0 < when:
                    if state["skip"] or state["left"]:
                        return False
                    time.sleep(0.03)
                return True

            for when, fn in (first if first_run else quick):
                if not at(when):
                    break
                fn()
                up()
            if state["left"]:
                return
            if state["skip"]:
                finish_instantly()
            else:
                at(6.1 if first_run else 1.6)
            wait_ready()
            if not state["left"]:
                become_ready()
        except Exception:
            # أي خلل في الحركة لا يجب أن يعطّل التطبيق
            try:
                finish_instantly()
                wait_ready()
                if not state["left"]:
                    become_ready()
            except Exception:
                pass

    app.show(screen)
    if audio is not None:
        try:
            page.services.append(audio)  # يجب إبقاء مرجع للصوت وإلا توقف التشغيل
            page.update()
        except Exception:
            pass
    spawn(page, play)
