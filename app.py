"""Web UI. Run with:  streamlit run app.py

Everything runs on your own machine; files are processed in memory and
never stored or uploaded anywhere.
"""

import io
import shutil
import tempfile
import zipfile
from pathlib import Path

import streamlit as st
from PIL import Image

from toolkit import documents, ebook, images, markdown, media, pdf, upscale

st.set_page_config(page_title="Doc Toolkit", page_icon="📄", layout="centered")

IMG_TYPES = [e.lstrip(".") for e in images.INPUT_EXTS]
PAGES_HELP = "Examples: `1-3, 5` · `8-` (8 to the end) · `3,1,2` (reorder)"


# ------------------------------------------------------------------ helpers
def stem(f) -> str:
    return Path(f.name).stem


def run(fn, *args, **kwargs):
    """Call a toolkit function and show errors nicely instead of crashing."""
    try:
        with st.spinner("Working..."):
            return fn(*args, **kwargs)
    except Exception as e:  # noqa: BLE001 - show any failure to the user
        st.error(str(e))
        return None


def go(label: str, ready) -> bool:
    """Action button: always visible, enabled once a file is uploaded."""
    clicked = st.button(label, type="primary", disabled=not ready)
    if not ready:
        st.caption("⬆ Upload a file to start")
    return clicked


def download(data, filename, mime="application/pdf", original: int | None = None):
    msg = f"Done: {len(data) / 1024:.1f} KB"
    if original:
        pct = 100 - len(data) * 100 // max(1, original)
        msg += f" (was {original / 1024:.1f} KB, {pct}% smaller)"
    st.success(msg)
    st.download_button(f"⬇ Download {filename}", data, file_name=filename, mime=mime,
                       type="primary")


def download_zip(files: dict[str, bytes], filename: str):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)
    st.write(f"{len(files)} files created")
    download(buf.getvalue(), filename, "application/zip")


def preview(pdf_bytes: bytes, caption="Preview of page 1"):
    st.image(pdf.to_images(pdf_bytes, 60, "png", "1")[0], caption=caption, width=260)


def pdf_input(key: str):
    """PDF uploader; asks for the password if the file is locked.

    Returns (file, data) or (None, None) when nothing usable is uploaded yet.
    """
    f = st.file_uploader("PDF file", type="pdf", key=key)
    if not f:
        return None, None
    data = f.getvalue()
    if pdf.is_encrypted(data):
        pw = st.text_input("🔒 This PDF is password-protected. Password:",
                           type="password", key=f"{key}_pw")
        if not pw:
            return None, None
        try:
            data = pdf.unlock(data, pw)
        except ValueError as e:
            st.error(str(e))
            return None, None
    st.caption(f"{pdf.page_count(data)} pages · {len(data) / 1024:.0f} KB")
    return f, data


def img_input(key: str):
    f = st.file_uploader("Image", type=IMG_TYPES, key=key)
    if f:
        shown = f.getvalue()
        if Path(f.name).suffix.lower() in (".heic", ".heif", ".tif", ".tiff", ".ico"):
            shown = images.convert(shown, "png")  # browsers can't display these
        st.image(shown, caption=f"{f.name} · {len(f.getvalue()) / 1024:.0f} KB", width=260)
    return f


# --------------------------------------------------------------- PDF tools
def t_merge():
    files = st.file_uploader("PDFs (merged in upload order)", type="pdf",
                             accept_multiple_files=True)
    specs = []
    if files:
        st.write("Pages to take from each file (blank = all):")
        specs = [st.text_input(f"{f.name} ({pdf.page_count(f.getvalue())} pages)",
                               key=f"spec_{i}_{f.name}", placeholder="all", help=PAGES_HELP)
                 for i, f in enumerate(files)]
    if files and len(files) == 1:
        st.caption("Add at least one more PDF")
    if go("Merge", files and len(files) >= 2):
        out = run(pdf.merge, [(f.getvalue(), s or None) for f, s in zip(files, specs)])
        if out:
            download(out, "merged.pdf")


def t_extract():
    f, data = pdf_input("extract")
    spec = st.text_input("Pages to keep", placeholder="e.g. 17-35 or 1, 4-6", help=PAGES_HELP)
    if go("Extract", f and spec):
        out = run(pdf.extract, data, spec)
        if out:
            download(out, f"{stem(f)}_pages.pdf")


def t_delete():
    f, data = pdf_input("delete")
    spec = st.text_input("Pages to delete", placeholder="e.g. 1, 5-7", help=PAGES_HELP)
    if go("Delete pages", f and spec):
        out = run(pdf.delete_pages, data, spec)
        if out:
            download(out, f"{stem(f)}_trimmed.pdf")


def t_split():
    f, data = pdf_input("split")
    mode = st.radio("How", ["Two halves", "Every N pages"], horizontal=True)
    every = None
    if mode == "Every N pages":
        every = st.number_input("Pages per file", 1, 10_000, 10)
    if go("Split", f):
        chunks = run(pdf.split, data, every)
        if chunks:
            download_zip({f"{stem(f)}_part{i}.pdf": c for i, c in enumerate(chunks, 1)},
                         f"{stem(f)}_split.zip")


def t_rotate():
    f, data = pdf_input("rotate")
    deg = st.segmented_control("Rotate clockwise", [90, 180, 270], default=90,
                               format_func=lambda d: f"{d}°")
    spec = st.text_input("Pages to rotate", placeholder="all", help=PAGES_HELP)
    if go("Rotate", f):
        out = run(pdf.rotate, data, deg or 90, spec or None)
        if out:
            preview(out)
            download(out, f"{stem(f)}_rotated.pdf")


def t_compress_pdf():
    f, data = pdf_input("cpdf")
    level = st.select_slider("Compression", list(pdf.COMPRESS_LEVELS), value="medium",
                             help="light = barely visible change · strong = smallest file")
    dpi, q = pdf.COMPRESS_LEVELS[level]
    st.caption(f"Images are reduced to {dpi} DPI at JPEG quality {q}.")
    if go("Compress", f):
        out = run(pdf.compress, data, level)
        if out is data:
            st.warning("Couldn't make it smaller; this PDF has no large images.")
        elif out:
            download(out, f"{stem(f)}_compressed.pdf", original=len(data))


def t_numbers():
    f, data = pdf_input("numbers")
    c1, c2 = st.columns(2)
    pos = c1.selectbox("Position", ["bottom-center", "bottom-right", "bottom-left",
                                    "top-center", "top-right", "top-left"])
    presets = ["{n} / {total}", "Page {n} of {total}", "{n}", "Custom..."]
    style = c2.selectbox("Style", presets,
                         format_func=lambda s: s if s == "Custom..." else s.format(n=1, total=10))
    if style == "Custom...":
        style = st.text_input("Custom text", "Page {n}",
                              help="Use {n} for the page number and {total} for the page count")
    size = st.slider("Font size", 6, 24, 10)
    if go("Add numbers", f and style):
        out = run(pdf.add_page_numbers, data, pos, style, size)
        if out:
            preview(out)
            download(out, f"{stem(f)}_numbered.pdf")


def t_watermark():
    f, data = pdf_input("wm")
    text = st.text_input("Text", "CONFIDENTIAL")
    c1, c2 = st.columns(2)
    opacity = c1.slider("Visibility", 0.05, 0.5, 0.15, 0.05)
    size = c2.slider("Size", 20, 120, 60)
    if go("Add watermark", f and text):
        out = run(pdf.watermark, data, text, opacity, size)
        if out:
            preview(out)
            download(out, f"{stem(f)}_watermarked.pdf")


def t_blank():
    f, data = pdf_input("blank")
    pos = st.segmented_control("Where", ["top", "bottom"], default="top")
    h = st.slider("Height (points, 72 = 1 inch)", 10, 300, 75)
    if go("Apply", f):
        out = run(pdf.blank_region, data, h, pos or "top")
        if out:
            preview(out)
            download(out, f"{stem(f)}_clean.pdf")


def t_rebuild():
    f, data = pdf_input("rebuild")
    if go("Rebuild", f):
        out = run(pdf.rebuild, data)
        if out:
            download(out, f"{stem(f)}_printable.pdf")


def t_lock():
    f = st.file_uploader("PDF file", type="pdf", key="lock")
    pw = st.text_input("New password", type="password")
    pw2 = st.text_input("Repeat password", type="password")
    if pw and pw2 and pw != pw2:
        st.error("Passwords don't match")
    if go("Lock", f and pw and pw == pw2):
        out = run(pdf.lock, f.getvalue(), pw)
        if out:
            download(out, f"{stem(f)}_locked.pdf")


def t_unlock():
    f = st.file_uploader("Password-protected PDF", type="pdf", key="unlock")
    pw = st.text_input("Password", type="password")
    if go("Remove password", f and pw):
        out = run(pdf.unlock, f.getvalue(), pw)
        if out:
            download(out, f"{stem(f)}_unlocked.pdf")


def t_info():
    f, data = pdf_input("info")
    if f:
        st.table({k: str(v) for k, v in pdf.info(data).items()})
        preview(data, "First page")
    else:
        st.caption("⬆ Upload a PDF to see its details")


def t_to_images():
    f, data = pdf_input("toimg")
    c1, c2 = st.columns(2)
    fmt = c1.segmented_control("Format", ["png", "jpg"], default="png")
    dpi = c2.number_input("Resolution (DPI)", 36, 600, 150, step=50,
                          help="150 = screen · 300 = print")
    spec = st.text_input("Pages", placeholder="all", help=PAGES_HELP)
    if go("Convert", f):
        imgs = run(pdf.to_images, data, dpi, fmt or "png", spec or None)
        if imgs:
            st.image(imgs[0], caption="First image", width=260)
            download_zip({f"{stem(f)}_{i:03d}.{fmt}": d for i, d in enumerate(imgs, 1)},
                         f"{stem(f)}_images.zip")


def t_to_text():
    f, data = pdf_input("totext")
    if go("Extract text", f):
        text = pdf.to_text(data)
        if len(text.replace("--- Page", "").split()) < 5:
            st.warning("Almost no text found; this PDF is probably a scan (images only).")
        st.text_area("Text", text, height=300)
        download(text.encode(), f"{stem(f)}.txt", "text/plain")


# -------------------------------------------------------------- Image tools
def t_images_to_pdf():
    files = st.file_uploader("Images (in upload order)", type=IMG_TYPES,
                             accept_multiple_files=True)
    c1, c2 = st.columns(2)
    size = c1.selectbox("Page size", ["a4", "letter", "fit"],
                        format_func=lambda s: {"fit": "Fit to image"}.get(s, s.upper()))
    margin = c2.number_input("Margin (points)", 0, 200, 0 if size == "fit" else 20)
    if go("Create PDF", files):
        out = run(pdf.from_images, [f.getvalue() for f in files], size, margin)
        if out:
            preview(out)
            download(out, "images.pdf")


def t_compress_img():
    f = img_input("cimg")
    kb = st.number_input("Max size (KB)", 5, 10_000, 200)
    with st.expander("Advanced"):
        min_q = st.slider("Lowest JPEG quality allowed", 5, 90, 20,
                          help="Lower = smaller files but more blur/blockiness")
        min_w = st.number_input("Smallest width allowed (px)", 50, 5000, 320,
                                help="It shrinks the image if quality alone isn't enough")
    if go("Compress", f):
        res = run(images.compress_to_target, f.getvalue(), kb,
                  min_quality=min_q, min_width=min_w)
        if res:
            data, ok = res
            if not ok:
                st.warning(f"Couldn't get under {kb} KB; this is the smallest result. "
                           "Try lowering the limits under Advanced.")
            st.image(data, caption="Result", width=260)
            download(data, f"{stem(f)}_small.jpg", "image/jpeg", original=len(f.getvalue()))


def t_resize():
    f = img_input("resize")
    c1, c2 = st.columns(2)
    w = c1.number_input("Width (px)", 1, 10_000, 413)
    h = c2.number_input("Height (px)", 1, 10_000, 531)
    crop = st.toggle("Crop to fit (don't stretch)", value=True)
    if go("Resize", f):
        data = run(images.resize, f.getvalue(), w, h, crop)
        if data:
            st.image(data, caption="Result", width=260)
            download(data, f"{stem(f)}_{w}x{h}.jpg", "image/jpeg")


def t_convert():
    f = img_input("conv")
    fmt = st.selectbox("Convert to", list(images.FORMATS))
    quality = 92
    if fmt in ("jpg", "webp"):
        quality = st.slider("Quality", 30, 100, 92)
    if go("Convert", f):
        data = run(images.convert, f.getvalue(), fmt, quality)
        if data:
            download(data, f"{stem(f)}.{fmt}", "application/octet-stream")


def t_strip():
    f = img_input("strip")
    if f:
        exif = Image.open(io.BytesIO(f.getvalue())).getexif()
        st.write(f"Metadata fields found: **{len(exif)}**"
                 + (" — includes **GPS location**!" if 0x8825 in exif else ""))
    if go("Remove metadata", f):
        data = run(images.strip_metadata, f.getvalue())
        if data:
            ext = "png" if Path(f.name).suffix.lower() in (".heic", ".heif") \
                else Path(f.name).suffix.lstrip(".")
            download(data, f"{stem(f)}_clean.{ext}", "application/octet-stream")


def t_upscale():
    if not upscale.is_available():
        st.info("This tool needs PyTorch. Install it with "
                "`pip install -r requirements-upscale.txt`, then restart the app.")
    f = img_input("up")
    scale = st.segmented_control("Scale", [2, 4, 8], default=4, format_func=lambda s: f"{s}×")
    if go("Upscale", f and upscale.is_available()):
        data = run(upscale.upscale, f.getvalue(), scale or 4)
        if data:
            st.image(data, caption="Result")
            download(data, f"{stem(f)}_x{scale}.png", "image/png")


# ----------------------------------------------------------- Video & audio
def t_video_audio():
    mode = st.radio("Video source", ["Path on this computer (any size)", "Upload (up to 500 MB)"],
                    horizontal=True,
                    help="Paths skip the browser upload, so even multi-GB files work instantly.")
    sources: list[Path] = []
    upload = None
    if mode.startswith("Path"):
        raw = st.text_input("Video file or folder path",
                            placeholder="/Users/you/Movies/video.mp4  or  /Users/you/Movies",
                            help="Tip: in Finder, right-click a file, hold Option and "
                                 "choose 'Copy … as Pathname'.").strip().strip("'\"")
        if raw:
            p = Path(raw).expanduser()
            if p.is_dir():
                sources = sorted(f for f in p.iterdir() if f.suffix.lower() in media.VIDEO_EXTS)
                st.caption(f"{len(sources)} videos found" if sources else "No videos in that folder")
            elif p.is_file():
                sources = [p]
            else:
                st.error("Can't find that file or folder")
    else:
        upload = st.file_uploader("Video", type=[e.lstrip(".") for e in media.VIDEO_EXTS])

    if len(sources) == 1:
        try:
            info = media.probe(sources[0])
            st.caption(f"Length {media.fmt_time(info['duration'] or 0)} · audio: "
                       f"{info['audio_codec'] or 'none'} · "
                       f"{sources[0].stat().st_size / 1024 / 1024:.0f} MB")
        except ValueError as e:
            st.error(str(e))
            sources = []

    c1, c2 = st.columns(2)
    fmt = c1.selectbox("Audio format", ["mp3", "original", "m4a", "wav", "flac", "ogg", "opus"],
                       format_func=lambda f: "original (instant, no quality loss)"
                       if f == "original" else f.upper())
    bitrate = c2.select_slider("Quality", media.BITRATES, value="192k",
                               disabled=fmt in ("original", "wav", "flac"))
    with st.expander("Trim & options"):
        c3, c4 = st.columns(2)
        start = c3.text_input("Start", placeholder="0:00", help="e.g. 90, 1:30 or 1:02:30")
        end = c4.text_input("End", placeholder="end")
        mono = st.toggle("Mono (smaller, fine for speech)")

    if not go("Extract audio", sources or upload):
        return
    bar = st.progress(0.0, text="Starting...")

    def convert(src: Path, dst: Path, label: str):
        media.extract_audio(src, dst, fmt, bitrate, start or None, end or None, mono,
                            lambda f: bar.progress(f, text=f"{label} · {f:.0%}"))

    try:
        if upload:  # write the upload to a temp file so ffmpeg can stream it
            with tempfile.TemporaryDirectory() as tmp:
                src = Path(tmp) / Path(upload.name).name
                with open(src, "wb") as out:
                    shutil.copyfileobj(upload, out)
                ext = media.output_ext(fmt, media.probe(src)["audio_codec"])
                dst = src.with_name(f"{stem(upload)}_audio{ext}")
                convert(src, dst, upload.name)
                download(dst.read_bytes(), f"{stem(upload)}{ext}", "audio/mpeg")
        else:
            done = []
            for i, src in enumerate(sources, 1):
                ext = media.output_ext(fmt, media.probe(src)["audio_codec"])
                dst = src.with_suffix(ext)
                if dst.exists():
                    dst = src.with_name(f"{src.stem}_audio{ext}")
                convert(src, dst, f"[{i}/{len(sources)}] {src.name}")
                done.append(dst)
            st.success("Saved next to the original:\n\n" +
                       "\n".join(f"- `{d}` ({d.stat().st_size / 1024 / 1024:.1f} MB)" for d in done))
            if len(done) == 1 and done[0].stat().st_size < 200 * 1024 * 1024:
                st.download_button(f"⬇ Download {done[0].name}", done[0].read_bytes(),
                                   file_name=done[0].name, mime="audio/mpeg")
        bar.progress(1.0, text="Done")
    except (ValueError, RuntimeError) as e:
        bar.empty()
        st.error(str(e))


# ----------------------------------------------------------- Convert to PDF
def t_office():
    ok = documents.office_available()
    if not ok:
        st.info("This tool needs **LibreOffice** (free): `brew install --cask libreoffice` "
                "or download from libreoffice.org, then restart the app.")
    f = st.file_uploader("Word, PowerPoint or Excel file",
                         type=[e.lstrip(".") for e in documents.OFFICE_EXTS])
    if go("Convert", f and ok):
        out = run(documents.office_to_pdf, f.getvalue(), f.name)
        if out:
            preview(out)
            download(out, f"{stem(f)}.pdf")


def t_epub():
    f = st.file_uploader("EPUB book", type="epub")
    size = st.selectbox("Page size", ["letter", "a4"], format_func=str.upper)
    fix = st.toggle("Fix s p a c e d - o u t letters", value=True)
    chapters = st.toggle("Start each chapter on a new page", value=True)
    if go("Convert", f):
        out = run(ebook.epub_to_pdf, f.getvalue(), size, fix, chapters)
        if out:
            preview(out)
            download(out, f"{stem(f)}.pdf")


def t_text():
    f = st.file_uploader("Text file", type=["txt", "log", "csv", "py", "json", "md"])
    mono = st.toggle("Keep exact spacing (code / logs)")
    size = st.selectbox("Page size", ["a4", "letter"], format_func=str.upper)
    if go("Convert", f):
        out = run(documents.text_to_pdf, f.getvalue(), size, mono)
        if out:
            preview(out)
            download(out, f"{stem(f)}.pdf")


def t_md():
    ok = markdown.is_available()
    if not ok:
        st.info("This tool needs **pandoc** and **xelatex**: "
                "`brew install pandoc && brew install --cask basictex`, then restart the app.")
    f = st.file_uploader("Markdown file", type=["md", "markdown"])
    toc = st.toggle("Table of contents", value=True)
    numbered = st.toggle("Number the sections", value=True)
    font = st.text_input("Font (optional)", placeholder="Times New Roman")
    if go("Convert", f and ok):
        out = run(markdown.markdown_to_pdf, f.getvalue(), toc=toc,
                  number_sections=numbered, main_font=font or None)
        if out:
            preview(out)
            download(out, f"{stem(f)}.pdf")


# --------------------------------------------------------------- navigation
# section -> [(function, title, icon, description)]
TOOLS = {
    "PDF · Organize": [
        (t_merge, "Merge PDFs", "🔗", "Join several PDFs, choosing pages from each."),
        (t_extract, "Extract pages", "✂️", "Keep only some pages, or reorder them."),
        (t_delete, "Delete pages", "🗑️", "Remove pages you don't need."),
        (t_split, "Split PDF", "📑", "Into two halves or N-page chunks."),
        (t_rotate, "Rotate pages", "🔄", "Turn pages 90 / 180 / 270°."),
    ],
    "PDF · Edit": [
        (t_compress_pdf, "Compress PDF", "🗜️", "Make a PDF small enough to email or upload."),
        (t_numbers, "Page numbers", "🔢", "Stamp page numbers on every page."),
        (t_watermark, "Watermark", "💧", "Diagonal text like COPY or DRAFT."),
        (t_blank, "Blank header/footer", "⬜", "White out a strip on every page, e.g. a banner."),
        (t_rebuild, "Rebuild for printing", "🖨️", "Redraw pages into a fresh PDF to fix printing problems."),
    ],
    "PDF · Security & export": [
        (t_lock, "Lock with password", "🔒", "Add a password (AES-256 encryption)."),
        (t_unlock, "Remove password", "🔓", "Remove a password you know."),
        (t_info, "PDF info", "ℹ️", "Pages, size, author and a preview."),
        (t_to_images, "PDF to images", "🖼️", "Each page as a PNG or JPG."),
        (t_to_text, "PDF to text", "📝", "Extract all the text."),
    ],
    "Images": [
        (t_images_to_pdf, "Images to PDF", "📄", "Photos or scans into one PDF."),
        (t_compress_img, "Compress image", "📉", "Get under an upload size limit."),
        (t_resize, "Resize / passport photo", "📐", "Exact pixel size without stretching."),
        (t_convert, "Convert format", "🔁", "HEIC, PNG, WEBP, JPG, ICO and more."),
        (t_strip, "Remove metadata", "🕵️", "Strip GPS location and camera info from photos."),
        (t_upscale, "AI upscale", "✨", "Make small images bigger and sharper (optional)."),
    ],
    "Video & audio": [
        (t_video_audio, "Video to audio", "🎵", "Extract MP3/M4A/WAV/... from videos of any size."),
    ],
    "Convert to PDF": [
        (t_office, "Word / PowerPoint / Excel", "📘", "Office documents to PDF (needs LibreOffice)."),
        (t_epub, "EPUB ebook", "📚", "Ebook to a clean, printable PDF."),
        (t_text, "Text file", "📃", "Plain text, code or logs to PDF."),
        (t_md, "Markdown", "📓", "Markdown notes to a formatted PDF (needs pandoc)."),
    ],
}


def make_page(fn, title, icon, desc):
    def page():
        st.header(f"{icon} {title}")
        st.caption(desc)
        fn()
    return st.Page(page, title=title, icon=icon, url_path=fn.__name__[2:])


PAGES = {section: [make_page(*t) for t in tools] for section, tools in TOOLS.items()}


def home():
    st.title("📄 Doc Toolkit")
    st.write(f"**{sum(map(len, TOOLS.values()))} local tools** for PDFs, images and documents. "
             "Files are processed on your computer and never uploaded anywhere.")
    for section, tools in TOOLS.items():
        st.subheader(section)
        cols = st.columns(2)
        for i, (page, (_, title, icon, desc)) in enumerate(zip(PAGES[section], tools)):
            with cols[i % 2]:
                st.page_link(page, label=f"**{title}**", icon=icon)
                st.caption(desc)


nav = st.navigation({"": [st.Page(home, title="Home", icon="🏠", default=True)], **PAGES})
nav.run()
