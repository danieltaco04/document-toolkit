"""Command-line interface.

    python cli.py            -> interactive menu (asks you step by step)
    python cli.py --help     -> list of direct commands for scripting
"""

import argparse
import getpass
import sys
from pathlib import Path

from toolkit import documents, ebook, images, markdown, media, pdf


def read(path: str) -> bytes:
    p = Path(path).expanduser()
    if not p.is_file():
        sys.exit(f"File not found: {path}")
    return p.read_bytes()


def write(path: str | Path, data: bytes) -> None:
    Path(path).write_bytes(data)
    print(f"Saved {path} ({len(data) / 1024:.1f} KB)")


def out_path(a, src: str, suffix: str, ext: str | None = None) -> Path:
    """Use -o if given, else e.g. report.pdf -> report_rotated.pdf."""
    if a.output:
        return Path(a.output)
    p = Path(src)
    return p.with_name(f"{p.stem}{suffix}{ext or p.suffix}")


def write_many(src: str, chunks: list[bytes], outdir: str | None, suffix: str, ext: str):
    stem = Path(src).stem
    folder = Path(outdir) if outdir else Path(src).parent / f"{stem}{suffix}"
    folder.mkdir(parents=True, exist_ok=True)
    for i, data in enumerate(chunks, 1):
        write(folder / f"{stem}_{i:03d}{ext}", data)


# ------------------------------------------------------------------ PDF
def cmd_merge(a):
    parts = []
    for item in a.inputs:  # "file.pdf" or "file.pdf:1-3,5"
        path, spec = item, None
        if ":" in item and not Path(item).exists():
            path, spec = item.rsplit(":", 1)
        parts.append((read(path), spec))
    write(a.output or "merged.pdf", pdf.merge(parts))


def cmd_extract(a):
    write(out_path(a, a.input, "_pages"), pdf.extract(read(a.input), a.pages))


def cmd_delete(a):
    write(out_path(a, a.input, "_trimmed"), pdf.delete_pages(read(a.input), a.pages))


def cmd_split(a):
    write_many(a.input, pdf.split(read(a.input), a.every), a.outdir, "_split", ".pdf")


def cmd_rotate(a):
    write(out_path(a, a.input, "_rotated"), pdf.rotate(read(a.input), a.degrees, a.pages))


def cmd_compress_pdf(a):
    data = read(a.input)
    out = pdf.compress(data, a.level)
    if out is data:
        sys.exit("Couldn't make it smaller (no large images to compress)")
    write(out_path(a, a.input, "_compressed"), out)


def cmd_numbers(a):
    write(out_path(a, a.input, "_numbered"),
          pdf.add_page_numbers(read(a.input), a.position, a.format))


def cmd_watermark(a):
    write(out_path(a, a.input, "_watermarked"),
          pdf.watermark(read(a.input), a.text, a.opacity))


def cmd_blank(a):
    write(out_path(a, a.input, "_clean"),
          pdf.blank_region(read(a.input), a.height, a.position))


def cmd_rebuild(a):
    write(out_path(a, a.input, "_printable"), pdf.rebuild(read(a.input)))


def ask_password(confirm: bool = False) -> str:
    """Prompt with hidden typing, so the password never lands in shell history."""
    pw = getpass.getpass("Password: ")
    if confirm and getpass.getpass("Repeat password: ") != pw:
        sys.exit("Passwords didn't match")
    return pw


def cmd_lock(a):
    data = read(a.input)
    write(out_path(a, a.input, "_locked"), pdf.lock(data, a.password or ask_password(True)))


def cmd_unlock(a):
    data = read(a.input)
    write(out_path(a, a.input, "_unlocked"), pdf.unlock(data, a.password or ask_password()))


def cmd_info(a):
    for k, v in pdf.info(read(a.input)).items():
        print(f"{k:<13}{v}")


def cmd_to_images(a):
    write_many(a.input, pdf.to_images(read(a.input), a.dpi, a.format, a.pages),
               a.outdir, "_images", f".{a.format}")


def cmd_to_text(a):
    write(out_path(a, a.input, "", ".txt"), pdf.to_text(read(a.input)).encode())


# --------------------------------------------------------------- images
def cmd_images_to_pdf(a):
    files = []
    for item in a.inputs:  # files or folders
        p = Path(item)
        if p.is_dir():
            files += sorted(f for f in p.iterdir() if f.suffix.lower() in images.INPUT_EXTS)
        else:
            files.append(p)
    if not files:
        sys.exit("No images found")
    write(a.output or "images.pdf",
          pdf.from_images([read(str(f)) for f in files], a.page_size, a.margin))


def cmd_convert(a):
    write(out_path(a, a.input, "", f".{a.to}"), images.convert(read(a.input), a.to))


def cmd_compress(a):
    data, ok = images.compress_to_target(read(a.input), a.target_kb,
                                         min_quality=a.min_quality, min_width=a.min_width)
    write(out_path(a, a.input, "_small", ".jpg"), data)
    if not ok:
        print(f"Warning: could not reach {a.target_kb} KB; "
              "try a lower --min-width or --min-quality")


def cmd_resize(a):
    write(out_path(a, a.input, f"_{a.width}x{a.height}", ".jpg"),
          images.resize(read(a.input), a.width, a.height, crop=not a.stretch))


def cmd_strip(a):
    ext = ".png" if Path(a.input).suffix.lower() in (".heic", ".heif") else None
    write(out_path(a, a.input, "_clean", ext), images.strip_metadata(read(a.input)))


def cmd_upscale(a):
    from toolkit import upscale
    if not upscale.is_available():
        sys.exit("Install optional deps first: pip install -r requirements-upscale.txt")
    write(out_path(a, a.input, f"_x{a.scale}", ".png"), upscale.upscale(read(a.input), a.scale))


# ------------------------------------------------------------ to PDF
def cmd_office(a):
    write(out_path(a, a.input, "", ".pdf"), documents.office_to_pdf(read(a.input), a.input))


def cmd_epub(a):
    write(out_path(a, a.input, "", ".pdf"),
          ebook.epub_to_pdf(read(a.input), a.page_size, not a.no_spacing_fix))


def cmd_txt(a):
    write(out_path(a, a.input, "", ".pdf"),
          documents.text_to_pdf(read(a.input), a.page_size, a.mono))


def cmd_md(a):
    write(out_path(a, a.input, "", ".pdf"),
          markdown.markdown_to_pdf(read(a.input), toc=not a.no_toc, main_font=a.font))


# ------------------------------------------------------- video & audio
def cmd_audio(a):
    """Video(s) -> audio. Inputs may be files or folders. Streams from disk: any size."""
    files = []
    for item in a.inputs:
        p = Path(item).expanduser()
        if p.is_dir():
            files += sorted(f for f in p.iterdir() if f.suffix.lower() in media.VIDEO_EXTS)
        elif p.is_file():
            files.append(p)
        else:
            sys.exit(f"File not found: {item}")
    if not files:
        sys.exit("No video files found")
    if a.output and len(files) > 1:
        sys.exit("-o only works with a single input; use --outdir for several")

    for i, src in enumerate(files, 1):
        ext = media.output_ext(a.format, media.probe(src)["audio_codec"])
        dst = Path(a.output) if a.output else \
            (Path(a.outdir) if a.outdir else src.parent) / f"{src.stem}{ext}"
        dst.parent.mkdir(parents=True, exist_ok=True)
        label = f"[{i}/{len(files)}] {src.name}" if len(files) > 1 else src.name

        def show(frac, label=label):
            bar = "█" * int(frac * 30)
            print(f"\r{label}  {bar:<30} {frac:>4.0%}", end="", flush=True)

        media.extract_audio(src, dst, a.format, a.bitrate, a.start, a.end, a.mono, show)
        print()
        write_msg = f"Saved {dst} ({dst.stat().st_size / 1024 / 1024:.1f} MB)"
        print(write_msg)


# ----------------------------------------------------------------- parser
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Local PDF / image / document toolkit. "
                    "Run with no arguments for the interactive menu.")
    sub = p.add_subparsers(dest="command", required=True, metavar="COMMAND")

    def cmd(name, func, help_, inputs="one"):
        s = sub.add_parser(name, help=help_, description=help_)
        if inputs == "one":
            s.add_argument("input")
        elif inputs == "many":
            s.add_argument("inputs", nargs="+")
        s.add_argument("-o", "--output", help="output file (default: next to the input)")
        s.set_defaults(func=func)
        return s

    pages_help = "1-based pages like '1-3, 5, 8-'"

    # PDF
    cmd("merge", cmd_merge, "Merge PDFs; pick pages with file.pdf:1-3,5", "many")
    cmd("extract", cmd_extract, "Keep only some pages (or reorder: 3,1,2)") \
        .add_argument("--pages", required=True, help=pages_help)
    cmd("delete", cmd_delete, "Delete some pages").add_argument("--pages", required=True, help=pages_help)
    s = cmd("split", cmd_split, "Split into halves or N-page chunks")
    s.add_argument("--every", type=int, help="pages per file (default: halves)")
    s.add_argument("--outdir")
    s = cmd("rotate", cmd_rotate, "Rotate pages clockwise")
    s.add_argument("--degrees", type=int, choices=[90, 180, 270], default=90)
    s.add_argument("--pages", help=pages_help + " (default: all)")
    cmd("compress-pdf", cmd_compress_pdf, "Make a PDF smaller") \
        .add_argument("--level", choices=list(pdf.COMPRESS_LEVELS), default="medium")
    s = cmd("numbers", cmd_numbers, "Add page numbers")
    s.add_argument("--position", default="bottom-center",
                   choices=[f"{v}-{h}" for v in ("bottom", "top") for h in ("center", "left", "right")])
    s.add_argument("--format", default="{n} / {total}", help="e.g. 'Page {n} of {total}'")
    s = cmd("watermark", cmd_watermark, "Diagonal text on every page")
    s.add_argument("--text", required=True)
    s.add_argument("--opacity", type=float, default=0.15)
    s = cmd("blank", cmd_blank, "White out a strip at the top/bottom of each page")
    s.add_argument("--height", type=float, default=75, help="points (72 = 1 inch)")
    s.add_argument("--position", choices=["top", "bottom"], default="top")
    cmd("rebuild", cmd_rebuild, "Redraw pages into a fresh, print-safe PDF")
    cmd("lock", cmd_lock, "Password-protect a PDF (asks for the password)").add_argument("--password", help="skip to be asked privately (recommended)")
    cmd("unlock", cmd_unlock, "Remove a PDF password (asks for the password)").add_argument("--password", help="skip to be asked privately (recommended)")
    cmd("info", cmd_info, "Show pages, size, author...")
    s = cmd("to-images", cmd_to_images, "Save pages as PNG/JPG")
    s.add_argument("--format", choices=["png", "jpg"], default="png")
    s.add_argument("--dpi", type=int, default=150)
    s.add_argument("--pages", help=pages_help)
    s.add_argument("--outdir")
    cmd("to-text", cmd_to_text, "Extract text to .txt")

    # Images
    s = cmd("images-to-pdf", cmd_images_to_pdf, "Combine images (or a folder) into one PDF", "many")
    s.add_argument("--page-size", choices=["a4", "letter", "fit"], default="a4")
    s.add_argument("--margin", type=int, default=20)
    cmd("convert", cmd_convert, "Convert an image (HEIC, PNG, WEBP...) to another format") \
        .add_argument("--to", choices=list(images.FORMATS), default="jpg")
    s = cmd("compress", cmd_compress, "Compress an image under a size limit")
    s.add_argument("--target-kb", type=int, default=200)
    s.add_argument("--min-quality", type=int, default=20)
    s.add_argument("--min-width", type=int, default=320)
    s = cmd("resize", cmd_resize, "Resize to exact pixels (crops, doesn't stretch)")
    s.add_argument("--width", type=int, required=True)
    s.add_argument("--height", type=int, required=True)
    s.add_argument("--stretch", action="store_true")
    cmd("strip", cmd_strip, "Remove EXIF/GPS metadata from a photo")
    cmd("upscale", cmd_upscale, "AI upscale (optional, needs PyTorch)") \
        .add_argument("--scale", type=int, choices=[2, 4, 8], default=4)

    # Video & audio
    s = cmd("audio", cmd_audio, "Extract audio from video files or folders (any size)", "many")
    s.add_argument("--format", choices=["original", *media.FORMATS], default="mp3",
                   help="'original' copies the audio without re-encoding (instant)")
    s.add_argument("--bitrate", choices=media.BITRATES, default="192k")
    s.add_argument("--start", help="trim start, e.g. 1:30")
    s.add_argument("--end", help="trim end, e.g. 1:02:00")
    s.add_argument("--mono", action="store_true")
    s.add_argument("--outdir")

    # To PDF
    cmd("office", cmd_office, "Word/PowerPoint/Excel to PDF (needs LibreOffice)")
    s = cmd("epub", cmd_epub, "EPUB to clean PDF")
    s.add_argument("--page-size", choices=["letter", "a4"], default="letter")
    s.add_argument("--no-spacing-fix", action="store_true")
    s = cmd("txt", cmd_txt, "Text file to PDF")
    s.add_argument("--page-size", choices=["a4", "letter"], default="a4")
    s.add_argument("--mono", action="store_true", help="keep exact spacing (code/logs)")
    s = cmd("md", cmd_md, "Markdown to PDF (needs pandoc + xelatex)")
    s.add_argument("--no-toc", action="store_true")
    s.add_argument("--font")
    return p


def main():
    if len(sys.argv) == 1:  # no arguments -> interactive menu
        import menu
        menu.run()
        return

    args = build_parser().parse_args()
    try:
        args.func(args)
    except (ValueError, RuntimeError) as e:
        sys.exit(f"Error: {e}")


if __name__ == "__main__":
    main()
