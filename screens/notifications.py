"""شاشة الإشعارات: الضغط على إشعار ينقل إلى القسم المطلوب."""
import flet as ft

from config import MUTED
from ui import bottom_bar, card, header, screen, spacer, txt, underline


def show(app):
    cards = []
    for n in app.notifications():
        unread = app.is_unread(n)
        dot = ft.Container(width=10, height=10, border_radius=5, bgcolor="#E53935") if unread else None
        sub = " • ".join(x for x in (n.get("date"), n.get("body")) if x)
        cards.append(
            card(
                n.get("title", ""),
                subtitle=sub or None,
                trailing=dot,
                on_click=lambda e, n=n: app.open_notification(n),
            )
        )
    if not cards:
        cards = [txt("لا توجد إشعارات حاليًا.", 15, False, MUTED)]

    body = ft.Column(
        [header("الإشعارات", app.start), underline(), spacer(28), ft.Column(cards, spacing=14), spacer(28)],
        scroll=ft.ScrollMode.AUTO,
        spacing=0,
    )
    app.show(screen(body, app.bottom_bar()), back=app.start)
    app.current = "notifications"
