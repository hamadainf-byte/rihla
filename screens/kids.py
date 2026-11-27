"""ركن براعم: شبكة صور التلوين وعارض الصورة مع الطباعة والتنزيل."""
import asyncio
import os
import struct
import urllib.request
import zlib

import flet as ft

from config import BG, BLUE, INK, LINE, MUTED, RED_TEXT
from ui import border, center, header, icon, make, ribbon, screen, spacer, txt, underline

PHOTOS = [
    {"title": "تلوين الطماطم", "src": "kids/image3.png", "file": "image3.png"},
    {"title": "تلوين التفاحة", "src": "kids/images.jpg", "file": "images.jpg"},
    {"title": "تلوين البرتقالة", "src": "kids/images1.jpg", "file": "images1.jpg"},
]

_BYTES_CACHE = {}


def _fit_contain():
    return ft.BoxFit.CONTAIN if hasattr(ft, "BoxFit") else ft.ImageFit.CONTAIN


def _fit_cover():
    return ft.BoxFit.COVER if hasattr(ft, "BoxFit") else ft.ImageFit.COVER


def _asset_file_path(src):
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, "assets", src.replace("/", os.sep))


def _load_image_bytes(src):
    if src in _BYTES_CACHE:
        return _BYTES_CACHE[src]
    if src.startswith(("http://", "https://")):
        req = urllib.request.Request(src, headers={"User-Agent": "rihla-app"})
        with urllib.request.urlopen(req, timeout=20) as r:
            data = r.read()
    else:
        path = _asset_file_path(src)
        with open(path, "rb") as f:
            data = f.read()
    _BYTES_CACHE[src] = data
    return data


def _jpeg_size(data):
    i = 2
    n = len(data)
    while i < n:
        while i < n and data[i] == 0xFF:
            i += 1
        if i >= n:
            break
        marker = data[i]
        i += 1
        if marker in (0xD8, 0xD9) or (0xD0 <= marker <= 0xD7):
            continue
        if i + 2 > n:
            break
        seg_len = struct.unpack(">H", data[i : i + 2])[0]
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            h, w = struct.unpack(">HH", data[i + 3 : i + 7])
            return w, h
        i += seg_len
    raise ValueError("تعذّر قراءة أبعاد صورة JPEG")


def _png_to_rgb_and_size(data):
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("ملف PNG غير صالح")
    pos = 8
    w = h = bit_depth = color_type = 0
    idat_chunks = []
    palette = None
    while pos < len(data):
        length = struct.unpack(">I", data[pos : pos + 4])[0]
        ctype = data[pos + 4 : pos + 8]
        cdata = data[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR":
            w, h, bit_depth, color_type, _comp, _filt, interlace = struct.unpack(">IIBBBBB", cdata)
            if bit_depth != 8 or interlace != 0:
                raise ValueError("تنسيق PNG غير مدعوم للتحويل المباشر")
        elif ctype == b"PLTE":
            palette = cdata
        elif ctype == b"IDAT":
            idat_chunks.append(cdata)
        elif ctype == b"IEND":
            break

    raw = zlib.decompress(b"".join(idat_chunks))
    bpp = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[color_type]
    stride = w * bpp
    recon = bytearray(h * stride)
    src_i = 0

    def paeth(a, b, c):
        p = a + b - c
        pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
        if pa <= pb and pa <= pc:
            return a
        return b if pb <= pc else c

    for y in range(h):
        ftype = raw[src_i]
        src_i += 1
        row_start = y * stride
        prev_start = (y - 1) * stride
        for x in range(stride):
            val = raw[src_i]
            src_i += 1
            a = recon[row_start + x - bpp] if x >= bpp else 0
            b = recon[prev_start + x] if y > 0 else 0
            c = recon[prev_start + x - bpp] if (y > 0 and x >= bpp) else 0
            if ftype == 1:
                val = (val + a) & 0xFF
            elif ftype == 2:
                val = (val + b) & 0xFF
            elif ftype == 3:
                val = (val + ((a + b) >> 1)) & 0xFF
            elif ftype == 4:
                val = (val + paeth(a, b, c)) & 0xFF
            recon[row_start + x] = val

    rgb = bytearray(w * h * 3)
    out_i = 0
    if color_type == 2:
        rgb[:] = recon
    elif color_type == 6:
        for i in range(0, len(recon), 4):
            r, g, b, a = recon[i], recon[i + 1], recon[i + 2], recon[i + 3]
            rgb[out_i] = (r * a + 255 * (255 - a)) // 255
            rgb[out_i + 1] = (g * a + 255 * (255 - a)) // 255
            rgb[out_i + 2] = (b * a + 255 * (255 - a)) // 255
            out_i += 3
    elif color_type == 0:
        for g in recon:
            rgb[out_i] = rgb[out_i + 1] = rgb[out_i + 2] = g
            out_i += 3
    elif color_type == 4:
        for i in range(0, len(recon), 2):
            g, a = recon[i], recon[i + 1]
            v = (g * a + 255 * (255 - a)) // 255
            rgb[out_i] = rgb[out_i + 1] = rgb[out_i + 2] = v
            out_i += 3
    elif color_type == 3 and palette is not None:
        for idx in recon:
            p = idx * 3
            rgb[out_i : out_i + 3] = palette[p : p + 3]
            out_i += 3
    return w, h, bytes(rgb)


def _image_to_pdf(img_bytes):
    """يحوّل صورة JPEG أو PNG إلى صفحة PDF (A4) صالحة للطباعة عبر flet_printing."""
    if img_bytes.startswith(b"\xff\xd8"):
        w, h = _jpeg_size(img_bytes)
        img_obj = (
            b"<< /Type /XObject /Subtype /Image /Width %d /Height %d "
            b"/ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length %d >>\nstream\n"
            % (w, h, len(img_bytes))
        ) + img_bytes + b"\nendstream"
    else:
        w, h, rgb = _png_to_rgb_and_size(img_bytes)
        comp = zlib.compress(rgb, level=6)
        img_obj = (
            b"<< /Type /XObject /Subtype /Image /Width %d /Height %d "
            b"/ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /FlateDecode /Length %d >>\nstream\n"
            % (w, h, len(comp))
        ) + comp + b"\nendstream"

    pw, ph = 595.0, 842.0
    margin = 36.0
    scale = min((pw - 2 * margin) / w, (ph - 2 * margin) / h)
    dw, dh = w * scale, h * scale
    dx, dy = (pw - dw) / 2.0, (ph - dh) / 2.0

    content = ("q %.2f 0 0 %.2f %.2f %.2f cm /Im0 Do Q\n" % (dw, dh, dx, dy)).encode("ascii")

    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
        b"/Resources << /XObject << /Im0 4 0 R >> >> /Contents 5 0 R >>",
        img_obj,
        (b"<< /Length %d >>\nstream\n" % len(content)) + content + b"\nendstream",
    ]

    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for idx, obj in enumerate(objects, 1):
        offsets.append(len(out))
        out.extend(("%d 0 obj\n" % idx).encode("ascii"))
        out.extend(obj)
        out.extend(b"\nendobj\n")

    xref_pos = len(out)
    out.extend(("xref\n0 %d\n" % (len(objects) + 1)).encode("ascii"))
    out.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        out.extend(("%010d 00000 n \n" % off).encode("ascii"))
    out.extend(
        ("trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, xref_pos)).encode("ascii")
    )
    return bytes(out)


def _service(app, attr, factory):
    svc = getattr(app, attr, None)
    if svc is None:
        svc = factory()
        app.page.services.append(svc)
        app.page.update()
        setattr(app, attr, svc)
    return svc


def _open_photo(app, photo):
    """يعرض الصورة المختارة مع زرّي الطباعة والتنزيل في الأعلى كما في عارض PDF."""
    state = {"data": None, "closed": False}
    holder = ft.Container(expand=True, alignment=center(), padding=12)

    def _back():
        if state["closed"]:
            return
        state["closed"] = True
        show(app)

    async def do_print():
        data = state["data"]
        if not data or state["closed"]:
            return
        try:
            from flet_printing import Printing

            pdf_bytes = await asyncio.to_thread(_image_to_pdf, data)
            pdf_name = os.path.splitext(photo["file"])[0] + ".pdf"
            printing = _service(app, "_printing", Printing)
            await printing.print_pdf(pdf_bytes, name=pdf_name)
        except Exception as ex:  # noqa: BLE001
            print("[kids] تعذّرت الطباعة المباشرة:", type(ex).__name__, ex)
            app._toast("تعذّرت الطباعة المباشرة على هذا الجهاز: %s" % ex)

    async def do_save():
        data = state["data"]
        if not data or state["closed"]:
            return
        ext = os.path.splitext(photo["file"])[1].lstrip(".").lower() or "png"
        try:
            picker = _service(app, "_picker", ft.FilePicker)
            saved_path = await picker.save_file(
                dialog_title="حفظ الصورة",
                file_name=photo["file"],
                file_type=ft.FilePickerFileType.CUSTOM,
                allowed_extensions=[ext],
                src_bytes=data,
            )
            if saved_path:
                app._toast("تم حفظ الصورة ✓")
        except Exception as ex:  # noqa: BLE001
            print("[kids] تعذّر حفظ الصورة:", type(ex).__name__, ex)
            app._toast("تعذّر حفظ الصورة مباشرة.")

    def tool(icon_name, tip, handler):
        return make(
            ft.Container,
            content=icon(icon_name, color=BLUE, size=22),
            width=38,
            height=38,
            border_radius=19,
            alignment=center(),
            ink=True,
            tooltip=tip,
            on_click=handler,
            border=border(LINE, 1),
        )

    print_btn = tool("print_rounded", "طباعة", lambda e: app.page.run_task(do_print))
    save_btn = tool("download_rounded", "تنزيل", lambda e: app.page.run_task(do_save))

    def set_buttons(enabled):
        for b in (print_btn, save_btn):
            b.opacity = 1 if enabled else 0.35

    title_text = make(
        ft.Text,
        value=photo["title"],
        size=17,
        weight=ft.FontWeight.BOLD,
        color=BLUE,
        max_lines=1,
        overflow=ft.TextOverflow.ELLIPSIS,
    )

    top = ft.Row(
        [
            ft.Container(
                icon("arrow_forward_rounded", color=INK),
                on_click=lambda e: _back(),
                padding=10,
                border_radius=22,
                ink=True,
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

    holder.content = ft.Column(
        [ft.ProgressRing(), spacer(12), txt("جارٍ تحميل الصورة…", 14, False, MUTED)],
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        alignment=ft.MainAxisAlignment.CENTER,
    )

    page = ft.Container(
        ft.Column(
            [
                spacer(28),
                top,
                ft.Container(height=1.5, bgcolor=BLUE),
                holder,
            ],
            spacing=0,
            expand=True,
        ),
        bgcolor=BG,
        expand=True,
    )

    async def load_photo():
        set_buttons(False)
        try:
            data = await asyncio.to_thread(_load_image_bytes, photo["src"])
            if state["closed"]:
                return
            state["data"] = data
            holder.content = ft.Image(
                src=photo["src"],
                fit=_fit_contain(),
            )
            set_buttons(True)
        except Exception as ex:  # noqa: BLE001
            if state["closed"]:
                return
            print("[kids] فشل تحميل الصورة:", type(ex).__name__, ex)
            holder.content = ft.Column(
                [
                    icon("error_outline_rounded", color=RED_TEXT, size=40),
                    spacer(8),
                    txt("تعذّر العثور على الصورة في مجلد assets/kids", 14, True, INK, ft.TextAlign.CENTER),
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                alignment=ft.MainAxisAlignment.CENTER,
            )
        app.page.update()

    app.show(page, back=_back)
    app.page.run_task(load_photo)


def show(app):
    """يعرض الصور المرفقة في شبكة شبيهة بمعرض الصور (مثل Google Photos)."""

    def _back():
        if getattr(app, "year", None):
            app.go_subjects()
        else:
            app.go_year()

    tiles = []
    for ph in PHOTOS:
        tile = ft.Container(
            content=ft.Image(
                src=ph["src"],
                fit=_fit_cover(),
                expand=True,
            ),
            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            ink=True,
            on_click=lambda e, p=ph: _open_photo(app, p),
        )
        tiles.append(tile)

    grid = make(
        ft.GridView,
        controls=tiles,
        runs_count=3,
        max_extent=130,
        child_aspect_ratio=1.0,
        spacing=3,
        run_spacing=3,
        expand=True,
    )

    body = ft.Column(
        [
            header("براعم", on_back=_back),
            underline(),
            spacer(14),
            grid,
        ],
        spacing=0,
        expand=True,
    )

    app.show(
        screen(body, app.bottom_bar(), ribbon_control=ribbon(app, app.go_year), ribbon_left=True),
        back=_back,
    )