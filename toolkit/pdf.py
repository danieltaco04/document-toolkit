"""PDF operations: merge, extract, split, blank out a region, rebuild."""

import io

from pypdf import PdfReader, PdfWriter

from .pages import parse_page_ranges


def _to_bytes(writer: PdfWriter) -> bytes:
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def page_count(pdf: bytes) -> int:
    return len(PdfReader(io.BytesIO(pdf)).pages)


def merge(parts: list[tuple[bytes, str | None]]) -> bytes:
    """Merge PDFs in order. Each part is (pdf_bytes, page_spec).

    page_spec uses 1-based ranges like "1-3, 5"; None means all pages.
    """
    writer = PdfWriter()
    for pdf, spec in parts:
        reader = PdfReader(io.BytesIO(pdf))
        for i in parse_page_ranges(spec, len(reader.pages)):
            writer.add_page(reader.pages[i])
    return _to_bytes(writer)


def extract(pdf: bytes, spec: str) -> bytes:
    """Keep only the selected pages, e.g. "17-35"."""
    return merge([(pdf, spec)])


def split(pdf: bytes, every: int | None = None) -> list[bytes]:
    """Split a PDF into chunks of `every` pages (default: two halves)."""
    reader = PdfReader(io.BytesIO(pdf))
    total = len(reader.pages)
    if every is None:
        every = max(1, (total + 1) // 2)
    if every < 1:
        raise ValueError("Chunk size must be at least 1 page")

    chunks = []
    for start in range(0, total, every):
        writer = PdfWriter()
        for i in range(start, min(start + every, total)):
            writer.add_page(reader.pages[i])
        chunks.append(_to_bytes(writer))
    return chunks


def blank_region(pdf: bytes, height: float = 75, position: str = "top") -> bytes:
    """Paint a white strip over the top or bottom of every page.

    Useful for removing a header/footer banner. `height` is in PDF points
    (72 points = 1 inch).
    """
    import pymupdf as fitz

    doc = fitz.open(stream=pdf, filetype="pdf")
    for page in doc:
        r = page.rect
        if position == "top":
            rect = fitz.Rect(0, 0, r.width, height)
        elif position == "bottom":
            rect = fitz.Rect(0, r.height - height, r.width, r.height)
        else:
            raise ValueError("position must be 'top' or 'bottom'")
        page.draw_rect(rect, fill=(1, 1, 1), color=None, overlay=True)
    out = doc.tobytes(garbage=4, deflate=True, clean=True)
    doc.close()
    return out


def rebuild(pdf: bytes) -> bytes:
    """Redraw every page into a brand-new PDF.

    Fixes many "won't print" / corrupted-structure issues by dropping the
    original document's odd internals while keeping the visual content.
    """
    import pymupdf as fitz

    src = fitz.open(stream=pdf, filetype="pdf")
    dst = fitz.open()
    for i, page in enumerate(src):
        new_page = dst.new_page(width=page.rect.width, height=page.rect.height)
        new_page.show_pdf_page(new_page.rect, src, i)
    out = dst.tobytes(garbage=4, deflate=True, clean=True)
    dst.close()
    src.close()
    return out


# --------------------------------------------------------------- page edits
def delete_pages(pdf: bytes, spec: str) -> bytes:
    """Remove the selected pages, keep everything else."""
    reader = PdfReader(io.BytesIO(pdf))
    drop = set(parse_page_ranges(spec, len(reader.pages)))
    if len(drop) == len(reader.pages):
        raise ValueError("That would delete every page")
    writer = PdfWriter()
    for i, page in enumerate(reader.pages):
        if i not in drop:
            writer.add_page(page)
    return _to_bytes(writer)


def rotate(pdf: bytes, degrees: int = 90, spec: str | None = None) -> bytes:
    """Rotate pages clockwise by 90/180/270 degrees (all pages by default)."""
    if degrees % 90:
        raise ValueError("Rotation must be 90, 180 or 270")
    reader = PdfReader(io.BytesIO(pdf))
    targets = set(parse_page_ranges(spec, len(reader.pages)))
    writer = PdfWriter()
    for i, page in enumerate(reader.pages):
        if i in targets:
            page.rotate(degrees)
        writer.add_page(page)
    return _to_bytes(writer)


# ------------------------------------------------------------- size / quality
COMPRESS_LEVELS = {  # name -> (image DPI, JPEG quality)
    "light": (200, 85),
    "medium": (150, 70),
    "strong": (100, 50),
}


def compress(pdf: bytes, level: str = "medium") -> bytes:
    """Shrink a PDF by downsampling large images and cleaning up the file."""
    import pymupdf as fitz

    dpi, quality = COMPRESS_LEVELS[level]
    doc = fitz.open(stream=pdf, filetype="pdf")
    doc.rewrite_images(dpi_threshold=dpi + 10, dpi_target=dpi, quality=quality)
    out = doc.tobytes(garbage=4, deflate=True, clean=True)
    doc.close()
    return out if len(out) < len(pdf) else pdf  # never make it bigger


# ------------------------------------------------------------ add content
def add_page_numbers(pdf: bytes, position: str = "bottom-center",
                     template: str = "{n} / {total}", size: float = 10) -> bytes:
    """Stamp page numbers. template can use {n} and {total}."""
    import pymupdf as fitz

    doc = fitz.open(stream=pdf, filetype="pdf")
    total = len(doc)
    vert, horiz = position.split("-")
    align = {"left": fitz.TEXT_ALIGN_LEFT, "center": fitz.TEXT_ALIGN_CENTER,
             "right": fitz.TEXT_ALIGN_RIGHT}[horiz]
    for n, page in enumerate(doc, 1):
        r = page.rect
        y0 = 20 if vert == "top" else r.height - 20 - size * 1.5
        box = fitz.Rect(36, y0, r.width - 36, y0 + size * 2)
        page.insert_textbox(box, template.format(n=n, total=total),
                            fontsize=size, fontname="helv", align=align)
    out = doc.tobytes(garbage=3, deflate=True)
    doc.close()
    return out


def watermark(pdf: bytes, text: str, opacity: float = 0.15, size: float = 60) -> bytes:
    """Write large diagonal text across every page (e.g. 'COPY', 'DRAFT')."""
    import pymupdf as fitz

    doc = fitz.open(stream=pdf, filetype="pdf")
    for page in doc:
        r = page.rect
        center = fitz.Point(r.width / 2, r.height / 2)
        width = fitz.get_text_length(text, fontname="helv", fontsize=size)
        start = fitz.Point(center.x - width / 2, center.y + size / 3)
        page.insert_text(start, text, fontsize=size, fontname="helv",
                         color=(0.5, 0.5, 0.5), fill_opacity=opacity,
                         stroke_opacity=opacity,
                         morph=(center, fitz.Matrix(45)), overlay=True)
    out = doc.tobytes(garbage=3, deflate=True)
    doc.close()
    return out


# ------------------------------------------------------------------ security
def is_encrypted(pdf: bytes) -> bool:
    return PdfReader(io.BytesIO(pdf)).is_encrypted


def lock(pdf: bytes, password: str) -> bytes:
    """Password-protect a PDF (AES-256)."""
    if not password:
        raise ValueError("Password can't be empty")
    writer = PdfWriter(clone_from=PdfReader(io.BytesIO(pdf)))
    writer.encrypt(user_password=password, owner_password=password,
                   algorithm="AES-256")
    return _to_bytes(writer)


def unlock(pdf: bytes, password: str) -> bytes:
    """Remove the password from a PDF you know the password for."""
    reader = PdfReader(io.BytesIO(pdf))
    if not reader.is_encrypted:
        raise ValueError("This PDF isn't password-protected")
    if not reader.decrypt(password):
        raise ValueError("Wrong password")
    return _to_bytes(PdfWriter(clone_from=reader))


# ---------------------------------------------------------- PDF <-> other
def to_text(pdf: bytes) -> str:
    """Extract all text (works for digital PDFs, not scanned images)."""
    import pymupdf as fitz

    doc = fitz.open(stream=pdf, filetype="pdf")
    pages = [f"--- Page {i} ---\n{p.get_text()}" for i, p in enumerate(doc, 1)]
    doc.close()
    return "\n".join(pages)


def to_images(pdf: bytes, dpi: int = 150, fmt: str = "png",
              spec: str | None = None) -> list[bytes]:
    """Render pages to PNG or JPG images."""
    import pymupdf as fitz

    doc = fitz.open(stream=pdf, filetype="pdf")
    out = []
    for i in parse_page_ranges(spec, len(doc)):
        pix = doc[i].get_pixmap(dpi=dpi)
        out.append(pix.tobytes("jpg" if fmt == "jpg" else "png"))
    doc.close()
    return out


PAPER = {"a4": (595, 842), "letter": (612, 792)}


def from_images(imgs: list[bytes], page_size: str = "fit", margin: int = 0) -> bytes:
    """Combine images (photos, scans, screenshots) into one PDF.

    page_size: "fit" (page = image size), "a4" or "letter" (image centred).
    """
    import pymupdf as fitz
    from .images import needs_rotation, open_image, to_jpeg

    doc = fitz.open()
    for data in imgs:
        img = open_image(data)
        # Re-encode anything PDF can't embed directly, or sideways phone photos
        raw_ok = img.format in ("JPEG", "PNG") and not needs_rotation(data)
        jpg = data if raw_ok else to_jpeg(data)
        if page_size == "fit":
            w, h = img.width * 72 / 96, img.height * 72 / 96  # 96 dpi -> points
            page = doc.new_page(width=w + 2 * margin, height=h + 2 * margin)
        else:
            pw, ph = PAPER[page_size]
            if img.width > img.height:  # landscape photo -> landscape page
                pw, ph = ph, pw
            page = doc.new_page(width=pw, height=ph)
        box = page.rect + (margin, margin, -margin, -margin)
        page.insert_image(box, stream=jpg, keep_proportion=True)
    out = doc.tobytes(garbage=3, deflate=True)
    doc.close()
    return out


def info(pdf: bytes) -> dict:
    """Basic facts about a PDF."""
    reader = PdfReader(io.BytesIO(pdf))
    if reader.is_encrypted:
        return {"Encrypted": "yes (unlock it to see more)",
                "Size": f"{len(pdf) / 1024:.1f} KB"}
    meta = reader.metadata or {}
    first = reader.pages[0].mediabox if reader.pages else None
    return {
        "Pages": len(reader.pages),
        "Size": f"{len(pdf) / 1024:.1f} KB",
        "Page size": f"{float(first.width):.0f} x {float(first.height):.0f} pt"
                     if first else "-",
        "Title": meta.get("/Title") or "-",
        "Author": meta.get("/Author") or "-",
        "Created with": meta.get("/Producer") or "-",
    }
