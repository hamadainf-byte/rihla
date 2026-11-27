import os

import flet as ft

from app import App
from config import APP_NAME, BG


def setup(page):
    page.title = APP_NAME
    page.padding = 0
    page.bgcolor = BG
    page.theme_mode = ft.ThemeMode.LIGHT

    # الاتجاه من اليمين إلى اليسار
    try:
        page.rtl = True
    except Exception:
        pass

    # حجم نافذة الحاسوب يشبه الهاتف أثناء التجربة
    try:
        page.window.width = 390
        page.window.height = 844
    except Exception:
        pass

    # الخطوط اختيارية: Cairo للنصوص، وArefRuqaa-Bold لعناوين الدفتر (ضعهما في assets/fonts)
    base = os.path.join(os.path.dirname(__file__), "assets", "fonts")
    fonts = {}
    if os.path.exists(os.path.join(base, "Cairo-Regular.ttf")):
        fonts["Cairo"] = "fonts/Cairo-Regular.ttf"
    if os.path.exists(os.path.join(base, "ArefRuqaa-Bold.ttf")):
        fonts["ArefRuqaa"] = "fonts/ArefRuqaa-Bold.ttf"
    if fonts:
        page.fonts = fonts
    if "Cairo" in fonts:
        page.theme = ft.Theme(font_family="Cairo")


def main(page: ft.Page):
    setup(page)
    app = App(page)
    app.go_intro()


if __name__ == "__main__":
    if hasattr(ft, "run"):
        ft.run(main, assets_dir="assets")
    else:
        app_launcher = getattr(ft, "app", None)
        if callable(app_launcher):
            app_launcher(target=main, assets_dir="assets")
