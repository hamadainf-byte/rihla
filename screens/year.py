"""شاشة المرحلة والصف: ابتدائي ثم متوسط ثم ثانوي، وتظهر صفوف المرحلة المختارة فقط."""
import flet as ft

from config import BLUE, INK, MUTED, STAGES, YEARS, stage_of
from ui import bottom_bar, card, icon, screen, spacer, title_block, topbar, txt


def show(app, stage=None):
    stage = stage or stage_of(app.year)

    def pick_stage(key):
        return lambda e: app.go_year(stage=key)

    def pick_year(year_id):
        def handler(e):
            app.set_year(year_id)
            app.go_subjects()

        return handler

    stage_cards = []
    years_cards = []
    for key, name, years in STAGES:
        selected = key == stage
        stage_cards.append(
            card(
                name,
                on_click=pick_stage(key),
                bg=BLUE if selected else "#FFFFFF",
                fg="#FFFFFF" if selected else INK,
            )
        )
        if selected:
            for year_id, year_name in years:
                if year_id == app.year:
                    mark = icon("check_circle_rounded", color=BLUE)
                else:
                    mark = icon("chevron_left_rounded", color=MUTED)
                years_cards.append(card(year_name, on_click=pick_year(year_id), trailing=mark))

    if not years_cards:
        years_cards = [txt("اختر مرحلتك أولًا لتظهر صفوفها.", 15, False, MUTED)]

    body = ft.Column(
        [
            topbar(app),
            spacer(12),
            title_block("لننطلق معًا نحو التميز", ["اختر مرحلتك"], size=30),
            spacer(28),
            ft.Column(stage_cards, spacing=14),
            spacer(28),
            txt("اختر صفك", 22, True, BLUE, hand=True),
            spacer(8),
            ft.Column(years_cards, spacing=14),
            spacer(28),
        ],
        scroll=ft.ScrollMode.AUTO,
        spacing=0,
    )
    app.show(
        screen(body, app.bottom_bar()),
        back=app.go_subjects if app.year in YEARS else None,
    )
