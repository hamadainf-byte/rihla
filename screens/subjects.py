"""شاشة اختيار المادة: مواد الصف المختار، بورق الدفتر وشريط ملوّن لكل مادة."""
import flet as ft

import catalog
import greeting
from config import  BLUE, DEBUG, MUTED, SUBJECT_COLORS, TRACK_LABELS, subjects_for
from ui import bottom_bar, ribbon, screen, spacer, subject_card, teacher_note, title_block, topbar, txt


def show(app):
    cards: list[ft.Control] = [
        subject_card(
            name,
            SUBJECT_COLORS.get(sid, BLUE),
            on_click=lambda _e, sid=sid: app.go_subject(sid),
            tilt=(-1, 1, 0, 0)[i % 4],
        )
        for i, (sid, name) in enumerate(subjects_for(app.year))
    ]
    if not cards:
        cards = [txt("اختر صفك أولًا من الشاشة الرئيسية.", 15, False, MUTED)]

    head, sub = app.greeting_today()
    after = [sub]
    track = TRACK_LABELS.get(app.year)
    if track:
        after.append("شعبة " + track)
    size = 40 if len(head) <= 16 else (32 if len(head) <= 22 else 26)

    debug: list[ft.Control] = [spacer(8), txt(catalog.status_text(), 11, False, MUTED)] if DEBUG else []
    body_controls: list[ft.Control] = [
        topbar(app),
        spacer(12),
        title_block(
            head,
            [greeting.arabic_date()],
            size=size,
            after=after,
            on_long_press=lambda _e: app.go_cover(edit=True),
        ),
        spacer(28),
        ft.Column(cards, spacing=28),
        spacer(28),
        teacher_note(app, app.ask_teacher),
        spacer(14),
        spacer(6),
        *debug,
    ]
    body = ft.Column(
        body_controls,
        scroll=ft.ScrollMode.AUTO,
        spacing=0,
    )
    app.show(screen(body, app.bottom_bar(), ribbon_control=ribbon(app, app.go_year)))
