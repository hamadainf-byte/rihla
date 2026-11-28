"""ركن براعم: 3 أقسام متساوية (أرقام وحروف، Coloring، Puzzle) بتجربة تفاعلية متكاملة."""
import asyncio
import base64
import os
import random
import struct
import urllib.request
import zlib

import flet as ft
try:
    import flet.canvas as cv
except ModuleNotFoundError:
    cv = getattr(ft, "canvas", None)

from config import BG, BLUE, INK, LINE, MUTED, RED_TEXT
from ui import border, center, header, icon, make, ribbon, screen, spacer, txt, underline

SECTION_ICONS = [
    {
        "key": "letters",
        "title": "أرقام وحروف",
        "src": "kids/horof.jpg",
    },
    {
        "key": "coloring",
        "title": "Coloring",
        "src": "kids/coloring.jpg",
    },
    {
        "key": "puzzle",
        "title": "Puzzle",
        "src": "kids/puzzle.jpg",
    },
]

COLORING_PHOTOS = [
    {"title": "تلوين الطماطم", "src": "kids/coloring_photos/image3.png", "file": "image3.png"},
    {"title": "تلوين التفاحة", "src": "kids/coloring_photos/images.jpg", "file": "images.jpg"},
    {"title": "تلوين البرتقالة", "src": "kids/coloring_photos/images1.jpg", "file": "images1.jpg"},
]

LETTERS_PHOTOS = [
    {"title": "تتبع الأرقام (1 - 4)", "src": "kids/letters_photos/horof2.jpg", "file": "horof2.jpg"},
    {"title": "ورقة عمل الرقم 2", "src": "kids/letters_photos/horof3.jpg", "file": "horof3.jpg"},
]

# صور افتراضية عبر روابط Wikimedia Commons المعتمدة لقسم Puzzle
PUZZLE_PHOTOS = [
    {
        "title": "قطة لطيفة",
        "src": "https://commons.wikimedia.org/wiki/Special:FilePath/Cat03.jpg?width=800",
    },
    {
        "title": "فراولة حمراء",
        "src": "https://commons.wikimedia.org/wiki/Special:FilePath/PerfectStrawberry.jpg?width=800",
    },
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


# ---------- عارض مشترك للصور مع زرَّي الطباعة والتنزيل ----------
def _open_photo_viewer(app, photo, on_back_gallery):
    """يعرض الصورة المختارة مع زرّي الطباعة والتنزيل في الأعلى."""
    state = {"data": None, "closed": False}
    holder = ft.Container(expand=True, alignment=center(), padding=12)

    def _back():
        if state["closed"]:
            return
        state["closed"] = True
        on_back_gallery()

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


# ---------- معرض مشترك بنمط Google Photos ----------
def _open_gallery(app, page_title, photos, on_back_to_kids):
    """يعرض الصور في شبكة واضحة شبيهة بـ Google Photos، وعند النقر يفتح العارض مع الطباعة والتنزيل."""

    def _back():
        on_back_to_kids()

    tiles = [
        ft.Container(
            content=ft.Image(
                src=ph["src"],
                fit=_fit_cover(),
                expand=True,
            ),
            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            ink=True,
            on_click=lambda e, p=ph: _open_photo_viewer(
                app,
                p,
                on_back_gallery=lambda: _open_gallery(app, page_title, photos, on_back_to_kids),
            ),
        )
        for ph in photos
    ]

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
            header(page_title, on_back=_back),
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


def _open_coloring(app):
    """معرض صور التلوين (Coloring)."""
    _open_gallery(app, "Coloring", COLORING_PHOTOS, on_back_to_kids=lambda: show(app))


def _open_letters(app):
    """معرض صور الأرقام والحروف بنمط Google Photos مع الطباعة والتنزيل."""
    _open_gallery(app, "أرقام وحروف", LETTERS_PHOTOS, on_back_to_kids=lambda: show(app))


# ---------- قسم Puzzle: قطع بازل حقيقية متفرقة وتركيبها يمين/يسار/أعلى/أسفل ----------
def _jigsaw_edges(piece_id, cols=3):
    """يحدّد شكل كل حافة للقطعة: +1 نتوء بارز، -1 تجويف غائر، 0 حافة خارجية مستقيمة."""
    r = piece_id // cols
    c = piece_id % cols

    top_map = {
        (0, 0): 0, (0, 1): 0, (0, 2): 0,
        (1, 0): -1, (1, 1): 1, (1, 2): -1,
        (2, 0): 1, (2, 1): -1, (2, 2): 1,
    }
    bottom_map = {
        (0, 0): 1, (0, 1): -1, (0, 2): 1,
        (1, 0): -1, (1, 1): 1, (1, 2): -1,
        (2, 0): 0, (2, 1): 0, (2, 2): 0,
    }
    left_map = {
        (0, 0): 0, (0, 1): -1, (0, 2): 1,
        (1, 0): 0, (1, 1): 1, (1, 2): -1,
        (2, 0): 0, (2, 1): -1, (2, 2): 1,
    }
    right_map = {
        (0, 0): 1, (0, 1): -1, (0, 2): 0,
        (1, 0): -1, (1, 1): 1, (1, 2): 0,
        (2, 0): 1, (2, 1): -1, (2, 2): 0,
    }
    return {
        "top": top_map[(r, c)],
        "right": right_map[(r, c)],
        "bottom": bottom_map[(r, c)],
        "left": left_map[(r, c)],
    }


def _build_jigsaw_path(x0, y0, size, edges):
    """يبني مسار قطعة بازل حقيقية عبر عناصر cv.Path (LineTo / CubicTo / Close)."""
    tab = size * 0.16
    neck = size * 0.08
    mid = size * 0.5

    line_cls = getattr(cv.Path, "LineTo", None) or getattr(cv, "PathLineTo", None)
    cubic_cls = getattr(cv.Path, "CubicTo", None) or getattr(cv, "PathCubicTo", None)
    close_cls = getattr(cv.Path, "Close", None) or getattr(cv, "PathClose", None)

    elements = []

    def add_line(x, y):
        if line_cls is not None:
            elements.append(line_cls(x, y))

    def add_cubic(cp1x, cp1y, cp2x, cp2y, x, y):
        if cubic_cls is not None:
            elements.append(cubic_cls(cp1x, cp1y, cp2x, cp2y, x, y))

    t = edges["top"]
    if t == 0:
        add_line(x0 + size, y0)
    else:
        d = -t
        add_line(x0 + mid - neck, y0)
        add_cubic(
            x0 + mid - neck, y0 + d * tab * 0.4,
            x0 + mid - tab, y0 + d * tab,
            x0 + mid, y0 + d * tab,
        )
        add_cubic(
            x0 + mid + tab, y0 + d * tab,
            x0 + mid + neck, y0 + d * tab * 0.4,
            x0 + mid + neck, y0,
        )
        add_line(x0 + size, y0)

    rt = edges["right"]
    if rt == 0:
        add_line(x0 + size, y0 + size)
    else:
        d = rt
        add_line(x0 + size, y0 + mid - neck)
        add_cubic(
            x0 + size + d * tab * 0.4, y0 + mid - neck,
            x0 + size + d * tab, y0 + mid - tab,
            x0 + size + d * tab, y0 + mid,
        )
        add_cubic(
            x0 + size + d * tab, y0 + mid + tab,
            x0 + size + d * tab * 0.4, y0 + mid + neck,
            x0 + size, y0 + mid + neck,
        )
        add_line(x0 + size, y0 + size)

    b = edges["bottom"]
    if b == 0:
        add_line(x0, y0 + size)
    else:
        d = b
        add_line(x0 + mid + neck, y0 + size)
        add_cubic(
            x0 + mid + neck, y0 + size + d * tab * 0.4,
            x0 + mid + tab, y0 + size + d * tab,
            x0 + mid, y0 + size + d * tab,
        )
        add_cubic(
            x0 + mid - tab, y0 + size + d * tab,
            x0 + mid - neck, y0 + size + d * tab * 0.4,
            x0 + mid - neck, y0 + size,
        )
        add_line(x0, y0 + size)

    lt = edges["left"]
    if lt == 0:
        add_line(x0, y0)
    else:
        d = -lt
        add_line(x0, y0 + mid + neck)
        add_cubic(
            x0 + d * tab * 0.4, y0 + mid + neck,
            x0 + d * tab, y0 + mid + tab,
            x0 + d * tab, y0 + mid,
        )
        add_cubic(
            x0 + d * tab, y0 + mid - tab,
            x0 + d * tab * 0.4, y0 + mid - neck,
            x0, y0 + mid - neck,
        )
        add_line(x0, y0)

    if close_cls is not None:
        elements.append(close_cls())

    return cv.Path(
        elements=elements,
        paint=ft.Paint(
            style=ft.PaintingStyle.STROKE,
            color=BLUE,
            stroke_width=2.0,
        ),
    )


def _make_jigsaw_piece_control(piece_id, img_src, cols=3, cell=78, stroke_color=BLUE, stroke_w=2.0):
    """يرسم قطعة بازل واحدة بشكلها المتموج وصورتها المقصوصة داخل الشكل."""
    pad = int(cell * 0.24)
    total_dim = cell + pad * 2
    r = piece_id // cols
    c = piece_id % cols
    edges = _jigsaw_edges(piece_id, cols)
    path = _build_jigsaw_path(pad, pad, cell, edges)
    if getattr(path, "paint", None) is not None:
        path.paint.color = stroke_color
        path.paint.stroke_width = stroke_w

    full_img = ft.Image(
        src=img_src,
        width=cell * cols,
        height=cell * cols,
        fit=_fit_cover(),
    )
    shifted_img = ft.Container(
        full_img,
        left=pad - c * cell,
        top=pad - r * cell,
        width=cell * cols,
        height=cell * cols,
    )
    clipped_photo = ft.Container(
        ft.Stack([shifted_img], clip_behavior=ft.ClipBehavior.HARD_EDGE),
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        width=total_dim,
        height=total_dim,
    )

    outline_canvas = cv.Canvas(
        [path],
        width=total_dim,
        height=total_dim,
    )

    return ft.Container(
        ft.Stack(
            [
                clipped_photo,
                outline_canvas,
            ],
            width=total_dim,
            height=total_dim,
        ),
        width=total_dim,
        height=total_dim,
    )


def _open_puzzle_board(app, photo):
    """يعرض قطع بازل متفرقة بأشكال بازل، ويسمح بوضع كل قطعة يمين/يسار/أعلى/أسفل القطع حتى تكتمل الصورة."""
    cols = 3
    total = cols * cols
    cell = 78
    step = cell + 4
    pad = int(cell * 0.24)
    board_span = step * cols + pad * 2

    state = {
        "img_src": photo["src"],
        "loading": True,
        "error": False,
        "placed": {},
        "scattered": [],
        "selected_piece": None,
    }

    def reset_state():
        seq = list(range(total))
        random.shuffle(seq)
        state["placed"] = {}
        state["scattered"] = seq
        state["selected_piece"] = None

    reset_state()

    status_txt = txt("", 14, True, BLUE, ft.TextAlign.CENTER)
    board_stage = ft.Stack([], width=board_span, height=board_span)
    scattered_wrap = ft.Row([], wrap=True, spacing=6, run_spacing=6, alignment=ft.MainAxisAlignment.CENTER)
    main_content = ft.Column([], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=0, expand=True)

    def available_target_slots():
        """يُرجع المواقع المتاحة للوضع: إذا كانت اللوحة فارغة يسمح بأي موقع، وإلا يسمح بالمواضع المجاورة (أعلى/أسفل/يمين/يسار) للقطع الموضوعة."""
        placed = state["placed"]
        if not placed:
            return list(range(total))

        candidates = set()
        for pos in placed:
            r, c = pos // cols, pos % cols
            if r > 0:
                candidates.add((r - 1) * cols + c)
            if r < cols - 1:
                candidates.add((r + 1) * cols + c)
            if c > 0:
                candidates.add(r * cols + (c - 1))
            if c < cols - 1:
                candidates.add(r * cols + (c + 1))

        return sorted(p for p in candidates if p not in placed)

    def dir_label(pos):
        """يُظهر اتجاه الوضع بالنسبة للقطع المجاورة."""
        placed = state["placed"]
        r, c = pos // cols, pos % cols
        if (r + 1) * cols + c in placed:
            return "أعلى"
        if (r - 1) * cols + c in placed:
            return "أسفل"
        if r * cols + (c + 1) in placed:
            return "يسار"
        if r * cols + (c - 1) in placed:
            return "يمين"
        return "هنا"

    def is_complete():
        return len(state["placed"]) == total and all(k == v for k, v in state["placed"].items())

    def place_piece_at(piece_id, target_pos):
        if target_pos in state["placed"]:
            return
        state["placed"][target_pos] = piece_id
        if piece_id in state["scattered"]:
            state["scattered"].remove(piece_id)
        state["selected_piece"] = None
        if piece_id != target_pos:
            app._toast("هذه القطعة لا تتطابق مع هذا الاتجاه، جرّب موضعًا آخر.")
        render_game()
        app.page.update()

    def remove_placed_piece(target_pos):
        piece_id = state["placed"].pop(target_pos, None)
        if piece_id is not None:
            state["scattered"].append(piece_id)
            state["selected_piece"] = piece_id
        render_game()
        app.page.update()

    def select_piece(piece_id):
        state["selected_piece"] = None if state["selected_piece"] == piece_id else piece_id
        render_game()
        app.page.update()

    def render_game():
        placed = state["placed"]
        sel = state["selected_piece"]
        allowed = available_target_slots() if sel is not None else []

        if is_complete():
            status_txt.value = "ممتاز! اكتملت الصورة بالكامل ✓"
            status_txt.color = "#1E6B4B"
        elif sel is not None:
            status_txt.value = "اختر اتجاه الوضع (أعلى / أسفل / يمين / يسار) على اللوحة:"
            status_txt.color = BLUE
        else:
            status_txt.value = "اختر قطعة بازل متفرقة ثم ضعها يمين أو يسار أو أعلى أو أسفل • المكتمل: %d / %d" % (
                len(placed),
                total,
            )
            status_txt.color = BLUE

        layers = []

        for pos, pid in placed.items():
            r, c = pos // cols, pos % cols
            x = pad + c * step - pad
            y = pad + r * step - pad
            piece_ctrl = _make_jigsaw_piece_control(
                pid,
                state["img_src"],
                cols=cols,
                cell=cell,
                stroke_color="#1E6B4B" if pos == pid else BLUE,
                stroke_w=2.2,
            )
            layers.append(
                ft.Container(
                    piece_ctrl,
                    left=x,
                    top=y,
                    ink=True,
                    tooltip="انقر لإرجاع القطعة",
                    on_click=lambda e, p=pos: remove_placed_piece(p),
                )
            )

        for pos in allowed:
            r, c = pos // cols, pos % cols
            x = pad + c * step
            y = pad + r * step
            lbl = dir_label(pos) if placed else "بداية"
            spot = ft.Container(
                txt(lbl, 11, True, BLUE, ft.TextAlign.CENTER),
                width=cell,
                height=cell,
                border_radius=12,
                bgcolor="#331F3FA8",
                border=border(BLUE, 1.8),
                alignment=center(),
                ink=True,
                on_click=lambda e, p=pos, pid=sel: place_piece_at(pid, p),
            )
            layers.append(ft.Container(spot, left=x, top=y))

        board_stage.controls = layers

        cards = []
        for pid in state["scattered"]:
            is_sel = sel == pid
            p_view = _make_jigsaw_piece_control(
                pid,
                state["img_src"],
                cols=cols,
                cell=cell,
                stroke_color="#FFB800" if is_sel else BLUE,
                stroke_w=2.6 if is_sel else 1.8,
            )
            cards.append(
                ft.Container(
                    p_view,
                    scale=1.06 if is_sel else 1.0,
                    ink=True,
                    on_click=lambda e, p=pid: select_piece(p),
                )
            )
        scattered_wrap.controls = cards

    def build_view():
        if state["loading"]:
            main_content.controls = [
                spacer(40),
                ft.ProgressRing(),
                spacer(12),
                txt("جارٍ تحميل صورة البازل…", 14, False, MUTED),
            ]
            return

        if state["error"]:
            main_content.controls = [
                spacer(30),
                icon("error_outline_rounded", color=RED_TEXT, size=40),
                spacer(10),
                txt("تعذّر تحميل الصورة. تحقق من الاتصال أو جرّب صورة أخرى.", 14, True, INK, ft.TextAlign.CENTER),
            ]
            return

        render_game()
        reset_btn = ft.Container(
            txt("بعثرة القطع من جديد", 14, True, "#FFFFFF", ft.TextAlign.CENTER),
            bgcolor=BLUE,
            border_radius=10,
            padding=10,
            ink=True,
            on_click=lambda e: (reset_state(), render_game(), app.page.update()),
        )

        main_content.controls = [
            spacer(8),
            status_txt,
            spacer(8),
            ft.Container(board_stage, alignment=center()),
            spacer(10),
            txt("القطع المتفرقة:", 13, True, INK, ft.TextAlign.CENTER),
            spacer(8),
            scattered_wrap,
            spacer(14),
            reset_btn,
            spacer(18),
        ]

    async def prepare_puzzle_image():
        try:
            raw = await asyncio.to_thread(_load_image_bytes, photo["src"])
            if raw.startswith(b"\xff\xd8"):
                mime = "image/jpeg"
            elif raw.startswith(b"\x89PNG"):
                mime = "image/png"
            else:
                mime = "image/jpeg"
            b64 = base64.b64encode(raw).decode("ascii")
            state["img_src"] = "data:%s;base64,%s" % (mime, b64)
            state["loading"] = False
            state["error"] = False
        except Exception as ex:  # noqa: BLE001
            print("[kids] فشل تحميل صورة البازل:", type(ex).__name__, ex)
            state["loading"] = False
            state["error"] = True
        build_view()
        app.page.update()

    build_view()

    body = ft.Column(
        [
            header(photo["title"], on_back=lambda e: _open_puzzle(app)),
            underline(),
            main_content,
        ],
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        scroll=ft.ScrollMode.AUTO,
        spacing=0,
        expand=True,
    )

    app.show(
        screen(body, app.bottom_bar(), ribbon_control=ribbon(app, app.go_year), ribbon_left=True),
        back=lambda: _open_puzzle(app),
    )
    app.page.run_task(prepare_puzzle_image)


def _open_puzzle(app):
    """يعرض صورًا افتراضية لقسم Puzzle؛ عند الضغط على صورة تُقسّم إلى قطع بازل متفرقة."""

    def _back():
        show(app)

    tiles = []
    for ph in PUZZLE_PHOTOS:
        card = ft.Container(
            ft.Column(
                [
                    ft.Container(
                        ft.Image(src=ph["src"], fit=_fit_cover(), expand=True),
                        expand=True,
                        width=140,
                        border_radius=10,
                        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                    ),
                    spacer(6),
                    txt(ph["title"], 13, True, BLUE, ft.TextAlign.CENTER),
                ],
                spacing=0,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            padding=8,
            bgcolor="#FFFDF6",
            border=border(BLUE, 1.5),
            border_radius=12,
            ink=True,
            on_click=lambda e, p=ph: _open_puzzle_board(app, p),
        )
        tiles.append(card)

    grid = make(
        ft.GridView,
        controls=tiles,
        runs_count=2,
        max_extent=175,
        child_aspect_ratio=0.92,
        spacing=10,
        run_spacing=10,
        expand=True,
    )

    body = ft.Column(
        [
            header("Puzzle", on_back=_back),
            underline(),
            spacer(10),
            txt("اختر صورة لتقسيمها إلى قطع بازل متفرقة وتركيبها:", 14, True, INK, ft.TextAlign.CENTER),
            spacer(12),
            grid,
        ],
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        spacing=0,
        expand=True,
    )

    app.show(
        screen(body, app.bottom_bar(), ribbon_control=ribbon(app, app.go_year), ribbon_left=True),
        back=_back,
    )


# ---------- الصفحة الرئيسية لركن براعم: 3 أقسام متساوية بإطار ملاصق لحواف الصورة ----------
def show(app):
    """يقسّم الشاشة على 3 أقسام متساوية ويجعل الإطار الأزرق ملاصقًا لحواف كل صورة."""

    def _back():
        if getattr(app, "year", None):
            app.go_subjects()
        else:
            app.go_year()

    handlers = {
        "letters": lambda e: _open_letters(app),
        "coloring": lambda e: _open_coloring(app),
        "puzzle": lambda e: _open_puzzle(app),
    }

    try:
        page_w = float(getattr(app.page, "width", None) or 390)
    except Exception:
        page_w = 390.0
    avail_w = max(180.0, page_w - 92.0)

    try:
        page_h = float(getattr(app.page, "height", None) or 844)
    except Exception:
        page_h = 844.0
    third_h = max(120.0, (page_h - 270.0) / 3.0)

    card_side = int(min(avail_w, third_h))

    big_cards = []
    for item in SECTION_ICONS:
        img = ft.Image(
            src=item["src"],
            width=card_side,
            height=card_side,
            fit=_fit_contain(),
        )
        tile = ft.Container(
            content=img,
            width=card_side,
            height=card_side,
            bgcolor="#FFFDF6",
            border=border(BLUE, 2),
            border_radius=14,
            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            ink=True,
            on_click=handlers[item["key"]],
        )
        big_cards.append(
            ft.Container(
                tile,
                alignment=center(),
                expand=1,
            )
        )

    split_screen = ft.Column(
        big_cards,
        spacing=6,
        expand=True,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
    )

    body = ft.Column(
        [
            header("براعم", on_back=_back),
            underline(),
            spacer(8),
            split_screen,
            spacer(8),
        ],
        spacing=0,
        expand=True,
    )

    app.show(
        screen(body, app.bottom_bar(), ribbon_control=ribbon(app, app.go_year), ribbon_left=True),
        back=_back,
    )