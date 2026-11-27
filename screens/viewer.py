"""شاشة عرض الملف داخل التطبيق: تجلب الـPDF المخصَّص وتعرضه هنا، وفي أعلاها زرّان صغيران:
طباعة (نافذة الطباعة الأصلية للهاتف) وتنزيل (حفظ نسخة في مكان يختاره المستخدم).

العرض والطباعة عبر الإضافة flet-printing (تغلّف مكتبة printing في Flutter)، والحفظ عبر FilePicker.
إن لم تتوفر الإضافة يبقى كل شيء يعمل: يُفتح الملف في تطبيق خارجي بدل العرض الداخلي.
"""
import asyncio
import os
import urllib.error
import urllib.parse
import urllib.request

import flet as ft

from config import BG, BLUE, INK, LINE, MUTED, PDF_MAX_MB, RED_TEXT
from ui import border, center, icon, make, spacer, txt

_CACHE = {}  # رابط ← بايتات الملف (حتى لا نُعيد التنزيل عند الطباعة بعد العرض)
_CACHE_MAX = 6


def is_pdf(url):
    """هل الرابط ملف PDF (وليس فيديو أو صفحة ويب)؟"""
    try:
        return urllib.parse.urlparse(url or "").path.lower().endswith(".pdf")
    except Exception:  # noqa: BLE001
        return False


def file_name(url, title=""):
    name = urllib.parse.unquote(os.path.basename(urllib.parse.urlparse(url or "").path)) or ""
    if not name.lower().endswith(".pdf"):
        safe = "".join(c for c in (title or "ملف") if c not in '\\/:*?"<>|').strip() or "ملف"
        name = safe + ".pdf"
    return name


def fetch_pdf(url, timeout=25):
    """يجلب الملف بايتات ويتحقق أنه PDF حقيقي وليس صفحة خطأ. يُستدعى داخل خيط."""
    if url in _CACHE:
        return _CACHE[url]
    req = urllib.request.Request(url, headers={"User-Agent": "rihla-app"})
    limit = int(PDF_MAX_MB * 1024 * 1024)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read(limit + 1)
    if len(data) > limit:
        raise ValueError("الملف أكبر من %d ميغابايت" % PDF_MAX_MB)
    if not data.startswith(b"%PDF"):
        raise ValueError("الرابط لا يعيد ملف PDF صالحًا")
    if len(_CACHE) >= _CACHE_MAX:
        _CACHE.pop(next(iter(_CACHE)))
    _CACHE[url] = data
    return data


def reason(ex, url=""):
    """سبب فشل الجلب بلغة مفهومة (مع رقم الخطأ واسم الملف)، فنعرف أهو ملف لم يُرفع أم اتصال؟"""
    name = file_name(url) if url else ""
    if isinstance(ex, urllib.error.HTTPError):
        if ex.code in (404, 410):
            return "الملف غير موجود على الموقع (%d)\n%s\nلعله لم يُرفع بعد أو اسمه تغيّر." % (ex.code, name)
        if ex.code >= 500:
            return "الموقع لم يجهز بعد (%d). انتظر دقيقة ثم أعد المحاولة.\n%s" % (ex.code, name)
        return "رفض الموقع الطلب (%d)\n%s" % (ex.code, name)
    if isinstance(ex, (urllib.error.URLError, TimeoutError, OSError)) and not isinstance(ex, ValueError):
        return "تعذّر الاتصال بالموقع. تحقق من الإنترنت."
    return "%s\n%s" % (ex, name)


def _size(n):
    return "%.1f MB" % (n / 1048576) if n >= 1048576 else "%d KB" % max(1, round(n / 1024))


def _pill(label, handler):
    """زر نصي صغير بإطار أزرق (لحالات الخطأ)."""
    return ft.Container(
        txt(label, 15, True, BLUE, ft.TextAlign.CENTER),
        width=210, height=44, alignment=center(), border_radius=22,
        border=border(BLUE, 1.5), ink=True, on_click=handler,
    )


def _preview(data, name):
    """عارض الصفحات من flet-printing، أو None إن لم تتوفر الإضافة."""
    try:
        from flet_printing import PdfPreview

        return PdfPreview(src=data, pdf_file_name=name, use_actions=False, expand=True)
    except Exception:  # noqa: BLE001
        return None


def _service(app, attr, factory):
    """خدمة (طباعة/حفظ) تُنشأ مرة واحدة وتُضاف إلى page.services."""
    svc = getattr(app, attr, None)
    if svc is None:
        svc = factory()
        app.page.services.append(svc)
        app.page.update()
        setattr(app, attr, svc)
    return svc


def show(app, title, url, back):
    """يعرض الملف. back: دالة بلا معاملات تعيد المستخدم إلى الشاشة التي جاء منها."""
    name = file_name(url, title)
    state = {"data": None}

    holder = ft.Container(expand=True, alignment=center())
    note = make(ft.Text, value="", size=12, color=MUTED, text_align=ft.TextAlign.CENTER)
    note_box = ft.Container(
        note, padding=8, alignment=center(), bgcolor=BG, ink=True,
        on_click=lambda e: app.open_url(url), visible=False,
    )

    def set_note(text):
        note.value = text
        note_box.visible = bool(text)

    # ---------- حالات الجسم ----------
    def loading():
        holder.content = ft.Column(
            [ft.ProgressRing(), spacer(14), txt("جارٍ تحميل الملف…", 15, False, MUTED, ft.TextAlign.CENTER)],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            alignment=ft.MainAxisAlignment.CENTER,
        )

    def message(text, retry=True):
        text = str(text)
        actions = []
        if retry:
            actions.append(_pill("إعادة المحاولة", lambda e: start()))
        actions.append(_pill("فتح في تطبيق آخر", lambda e: app.open_url(url)))
        holder.content = ft.Column(
            [
                icon("error_outline_rounded", color=RED_TEXT, size=44),
                spacer(8),
                txt(text, 15, True, INK, ft.TextAlign.CENTER),
                spacer(14),
                ft.Column(actions, spacing=10, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            alignment=ft.MainAxisAlignment.CENTER,
        )

    def loaded(data):
        state["data"] = data
        set_note("حُمّل الملف (%s) • إن لم يظهر محتواه اضغط هنا لفتحه في تطبيق آخر" % _size(len(data)))
        prev = _preview(data, name)
        if prev is None:
            message("تعذّر العرض داخل التطبيق", retry=False)
        else:
            holder.content = prev
        set_buttons(True)

    # ---------- الجلب ----------
    async def load():
        try:
            data = await asyncio.to_thread(fetch_pdf, url)
        except Exception as ex:  # noqa: BLE001
            print("[viewer] فشل جلب الملف:", type(ex).__name__, ex)
            message(reason(ex, url))
            set_note("")
            app.page.update()
            return
        loaded(data)
        app.page.update()

    def start():
        set_buttons(False)
        loading()
        app.page.update()
        app.page.run_task(load)

    # ---------- الطباعة ----------
    async def do_print():
        data = state["data"]
        if not data:
            return
        try:
            from flet_printing import Printing

            printing = _service(app, "_printing", Printing)
            await printing.print_pdf(data, name=name)
        except Exception as ex:  # noqa: BLE001
            print("[viewer] تعذّرت الطباعة الأصلية:", type(ex).__name__, ex)
            app.open_url(url)
            app._toast("فُتح الملف خارجيًا: اختر ⋮ ثم «طباعة».")

    # ---------- التنزيل ----------
    async def do_save():
        data = state["data"]
        if not data:
            return
        try:
            picker = _service(app, "_picker", ft.FilePicker)
            path = await picker.save_file(
                dialog_title="حفظ الملف",
                file_name=name,
                file_type=ft.FilePickerFileType.CUSTOM,
                allowed_extensions=["pdf"],
                src_bytes=data,
            )
            if path:
                app._toast("تم حفظ الملف ✓")
        except Exception as ex:  # noqa: BLE001
            print("[viewer] تعذّر الحفظ المباشر:", type(ex).__name__, ex)
            app.open_url(url)
            app._toast("فُتح رابط التنزيل في المتصفح.")

    # ---------- الشريط العلوي ----------
    def tool(icon_name, tip, handler):
        return make(
            ft.Container,
            content=icon(icon_name, color=BLUE, size=22),
            width=38, height=38, border_radius=19, alignment=center(),
            ink=True, tooltip=tip, on_click=handler,
            border=border(LINE, 1),
        )

    print_btn = tool("print_rounded", "طباعة", lambda e: app.page.run_task(do_print))
    save_btn = tool("download_rounded", "تنزيل", lambda e: app.page.run_task(do_save))

    def set_buttons(on):
        for b in (print_btn, save_btn):
            b.opacity = 1 if on else 0.35

    title_text = make(
        ft.Text, value=title or "ملف", size=17, weight=ft.FontWeight.BOLD, color=BLUE,
        max_lines=1, overflow=ft.TextOverflow.ELLIPSIS,
    )
    top = ft.Row(
        [
            ft.Container(
                icon("arrow_forward_rounded", color=INK),
                on_click=lambda e: back(), padding=10, border_radius=22, ink=True,
            ),
            ft.Container(title_text, expand=True),
            print_btn,
            ft.Container(width=6),
            save_btn,
            ft.Container(width=12),
        ],
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        spacing=0,
    )

    page = ft.Container(
        ft.Column([spacer(28), top, ft.Container(height=1.5, bgcolor=BLUE), holder, note_box], spacing=0, expand=True),
        bgcolor=BG,
        expand=True,
    )
    app.show(page, back=back)
    start()
