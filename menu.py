"""Interactive terminal menu. Run `python cli.py` (no arguments) to open it.

Every answer is checked as soon as you type it; if something is wrong the
menu explains why and asks again instead of crashing.
Tip: drag a file from Finder/Explorer into the terminal to paste its path.
"""

import getpass
import shlex
from pathlib import Path

from toolkit import documents, ebook, images, markdown, media, pdf, upscale
from toolkit.pages import parse_page_ranges

BOLD, DIM, GREEN, RED, YELLOW, RESET = (
    "\033[1m", "\033[2m", "\033[32m", "\033[31m", "\033[33m", "\033[0m")

YES = {"y", "yes", "yeah", "yep", "ok", "sure", "si", "s"}
NO = {"n", "no", "nope"}
BACK = {"back", "cancel"}


class Back(Exception):
    """Raised when the user types 'back' to return to the main menu."""


def warn(msg: str) -> None:
    print(f"{YELLOW}  ↳ {msg}{RESET}")


def info(msg: str) -> None:
    print(f"{DIM}{msg}{RESET}")


# ------------------------------------------------------------------ prompts
def ask(prompt: str, default: str | None = None, hint: str | None = None) -> str:
    """Ask a question. Enter keeps the default. 'back' returns to the menu."""
    extra = hint or (f"Enter = {default}" if default else None)
    suffix = f" {DIM}({extra}){RESET}" if extra else ""
    answer = input(f"{prompt}{suffix}: ").strip()
    if answer.lower() in BACK:
        raise Back
    return answer or (default or "")


def ask_yes(prompt: str, default: bool = True) -> bool:
    hint = "Y/n" if default else "y/N"
    while True:
        a = ask(prompt, hint=hint).lower()
        if not a:
            return default
        if a in YES:
            return True
        if a in NO:
            return False
        warn("Please answer y or n")


def ask_choice(prompt: str, options: list[str], default: str) -> str:
    """Pick from a short list; accepts the word, its first letter or its number."""
    listing = " / ".join(f"{i}) {o}" for i, o in enumerate(options, 1))
    while True:
        a = ask(f"{prompt}  {DIM}{listing}{RESET}", hint=f"Enter = {default}").lower()
        if not a:
            return default
        if a.isdigit() and 1 <= int(a) <= len(options):
            return options[int(a) - 1]
        for o in options:
            if a == o.lower() or a == o.lower()[0]:
                return o
        warn(f"Choose one of: {', '.join(options)}")


def ask_int(prompt: str, default: int, lo: int = 1, hi: int = 100_000) -> int:
    while True:
        a = ask(prompt, str(default))
        if a.lower() in YES:          # "y" means "sure, use the default"
            return default
        try:
            n = int(a.replace(",", ""))
        except ValueError:
            warn(f"Type a whole number like {default}")
            continue
        if lo <= n <= hi:
            return n
        warn(f"Must be between {lo} and {hi}")


def clean_path(raw: str) -> Path:
    """Accept typed paths and drag-and-drop (quotes, escaped spaces, ~)."""
    raw = raw.strip()
    try:
        parts = shlex.split(raw)
        raw = " ".join(parts) if parts else ""
    except ValueError:
        raw = raw.strip("'\"")
    return Path(raw).expanduser()


def ask_file(prompt: str, suffixes: tuple[str, ...], optional: bool = False) -> Path | None:
    hint = "drag the file here" + (", or Enter to finish" if optional else "")
    while True:
        raw = ask(prompt, hint=hint)
        if not raw:
            if optional:
                return None
            warn("Type or drag in a file path")
            continue
        p = clean_path(raw)
        if p.is_dir():
            warn("That's a folder; choose a file inside it")
        elif not p.is_file():
            warn(f"Can't find {p}")
        elif suffixes and p.suffix.lower() not in suffixes:
            warn(f"Expected a {' / '.join(suffixes)} file, got '{p.suffix or 'no extension'}'")
        else:
            return p


def ask_pages(prompt: str, total: int, allow_all: bool = True) -> str | None:
    """Ask for a page range and validate it right away. None = all pages."""
    hint = f"{total} pages; e.g. 1-3, 5" + (" · Enter = all" if allow_all else "")
    while True:
        a = ask(prompt, hint=hint)
        if allow_all and (not a or a.lower() in YES | {"all", "a"}):
            return None
        if not a:
            warn("Type the pages you want, e.g. 1-3, 5")
            continue
        try:
            parse_page_ranges(a, total)
            return a
        except ValueError as e:
            msg = str(e)
            if "invalid literal" in msg:
                msg = "Use numbers and dashes, like 2 or 1-3 or 1-3, 7, 10-"
            warn(msg)


def ask_output(default: Path) -> Path:
    """Where to save. Enter/y keeps the suggestion; a bare name goes next to it."""
    while True:
        a = ask("Save as", hint=f"Enter = {default}")
        if not a or a.lower() in YES:
            out = default
        elif a.lower() in NO:
            warn("Type a new file name or path, or press Enter to use the suggestion")
            continue
        else:
            out = clean_path(a)
            if out.is_dir():
                out = out / default.name
            elif out.parent == Path("."):      # just a name -> same folder
                out = default.parent / out.name
            if not out.suffix:
                out = out.with_suffix(default.suffix)

        if not out.parent.is_dir():
            warn(f"Folder doesn't exist: {out.parent}")
            continue
        if out.exists() and not ask_yes(f"{out.name} already exists. Overwrite?", False):
            continue
        return out


def save(path: Path, data: bytes) -> None:
    path.write_bytes(data)
    print(f"{GREEN}✓ Saved {path} ({len(data) / 1024:.1f} KB){RESET}")


def sibling(src: Path, suffix: str, ext: str | None = None) -> Path:
    """photo.png -> photo_small.jpg, next to the original file."""
    return src.with_name(f"{src.stem}{suffix}{ext or src.suffix}")


PDF, IMG = (".pdf",), images.INPUT_EXTS


# -------------------------------------------------------------------- tools
def t_merge():
    info("Add PDFs one at a time, in the order you want them.")
    parts, files = [], []
    while True:
        p = ask_file(f"PDF #{len(parts) + 1}", PDF, optional=len(parts) >= 2)
        if p is None:
            break
        data = p.read_bytes()
        spec = ask_pages(f"  Which pages of {p.name}?", pdf.page_count(data))
        parts.append((data, spec))
        files.append(p)
        print(f"{GREEN}  + {p.name} ({spec or 'all pages'}){RESET}")
    info(f"Merging: {' → '.join(f.name for f in files)}")
    out = ask_output(files[0].parent / "merged.pdf")
    save(out, pdf.merge(parts))


def t_extract():
    src, data = open_pdf()
    spec = ask_pages("Pages to keep", pdf.page_count(data), allow_all=False)
    out = ask_output(sibling(src, "_pages"))
    save(out, pdf.extract(data, spec))


def t_split():
    src, data = open_pdf()
    total = pdf.page_count(data)
    every = None
    if not ask_yes(f"Split into two halves? ({total} pages)"):
        every = ask_int("Pages per file", min(10, total), 1, total)
    chunks = pdf.split(data, every)
    if ask_yes(f"This makes {len(chunks)} files next to {src.name}. Continue?"):
        for i, chunk in enumerate(chunks, 1):
            save(sibling(src, f"_part{i}"), chunk)


def t_blank():
    info("Paints a white strip over every page, e.g. to hide a banner. 72 points = 1 inch.")
    src, data = open_pdf()
    pos = ask_choice("Where?", ["top", "bottom"], "top")
    height = ask_int("Strip height in points", 75, 1, 2000)
    out = ask_output(sibling(src, "_clean"))
    save(out, pdf.blank_region(data, height, pos))


def t_rebuild():
    info("Redraws every page into a new PDF. Fixes many printing problems.")
    src, data = open_pdf()
    save(ask_output(sibling(src, "_printable")), pdf.rebuild(data))


def t_compress():
    src = ask_file("Image file", IMG)
    print(f"  Current size: {src.stat().st_size / 1024:.0f} KB")
    kb = ask_int("Max size in KB", 200, 1)
    data, ok = images.compress_to_target(src.read_bytes(), kb)
    if not ok:
        warn(f"Couldn't get under {kb} KB; this is the smallest possible result.")
    save(ask_output(sibling(src, "_small", ".jpg")), data)


def t_resize():
    info("Common passport photo size: 413 x 531 px.")
    src = ask_file("Image file", IMG)
    w = ask_int("Width (px)", 413)
    h = ask_int("Height (px)", 531)
    crop = ask_yes("Crop to fit? (n = stretch)")
    out = ask_output(sibling(src, f"_{w}x{h}", ".jpg"))
    save(out, images.resize(src.read_bytes(), w, h, crop))


def t_epub():
    src = ask_file("EPUB file", (".epub",))
    size = ask_choice("Page size?", ["letter", "a4"], "letter")
    fix = ask_yes("Fix s p a c e d - o u t letters?")
    out = ask_output(src.with_suffix(".pdf"))
    info("Converting (big books can take a minute)...")
    save(out, ebook.epub_to_pdf(src.read_bytes(), size, fix))


def t_md():
    if not markdown.is_available():
        warn("Needs pandoc + xelatex. macOS: brew install pandoc && brew install --cask basictex")
        return
    src = ask_file("Markdown file", (".md", ".markdown"))
    toc = ask_yes("Add a table of contents?")
    font = ask("Font", hint="Enter = default") or None
    out = ask_output(src.with_suffix(".pdf"))
    save(out, markdown.markdown_to_pdf(src.read_bytes(), toc=toc, main_font=font))


def t_upscale():
    if not upscale.is_available():
        warn("Needs PyTorch: pip install -r requirements-upscale.txt")
        return
    src = ask_file("Image file", IMG)
    scale = int(ask_choice("Scale?", ["2", "4", "8"], "4"))
    out = ask_output(sibling(src, f"_x{scale}", ".png"))
    info("Upscaling (can take a while on CPU)...")
    save(out, upscale.upscale(src.read_bytes(), scale))


def ask_files(prompt: str, suffixes: tuple[str, ...], minimum: int = 1) -> list[Path]:
    """Collect several files; a folder adds every matching file inside it."""
    info("Add files one at a time (or a folder to take all of them). Enter when done.")
    files: list[Path] = []
    while True:
        raw = ask(f"{prompt} #{len(files) + 1}",
                  hint="drag here" + (", Enter to finish" if len(files) >= minimum else ""))
        if not raw:
            if len(files) >= minimum:
                return files
            warn(f"Add at least {minimum}")
            continue
        p = clean_path(raw)
        if p.is_dir():
            found = sorted(f for f in p.iterdir() if f.suffix.lower() in suffixes)
            if not found:
                warn("No matching files in that folder")
            for f in found:
                files.append(f)
                print(f"{GREEN}  + {f.name}{RESET}")
        elif p.is_file() and p.suffix.lower() in suffixes:
            files.append(p)
            print(f"{GREEN}  + {p.name}{RESET}")
        else:
            warn(f"Can't use {p} (needs {', '.join(suffixes)})")


def ask_password(prompt: str, confirm: bool = False) -> str:
    while True:
        pw = getpass.getpass(f"{prompt} (hidden while typing): ")
        if not pw:
            warn("Password can't be empty")
        elif confirm and getpass.getpass("Type it again: ") != pw:
            warn("Passwords didn't match")
        else:
            return pw


def open_pdf(prompt: str = "PDF file") -> tuple[Path, bytes]:
    """Ask for a PDF; if it's locked, ask for its password and unlock it."""
    src = ask_file(prompt, PDF)
    data = src.read_bytes()
    while pdf.is_encrypted(data):
        warn("This PDF is password-protected")
        try:
            data = pdf.unlock(data, ask_password("Password"))
        except ValueError as e:
            warn(str(e))
    return src, data


def save_many(src: Path, chunks: list[bytes], suffix: str, ext: str) -> None:
    folder = src.parent / f"{src.stem}{suffix}"
    if not ask_yes(f"Save {len(chunks)} files into the folder '{folder.name}'?"):
        return
    folder.mkdir(exist_ok=True)
    for i, data in enumerate(chunks, 1):
        save(folder / f"{src.stem}_{i:03d}{ext}", data)


def t_delete():
    src, data = open_pdf()
    spec = ask_pages("Pages to DELETE", pdf.page_count(data), allow_all=False)
    save(ask_output(sibling(src, "_trimmed")), pdf.delete_pages(data, spec))


def t_rotate():
    src, data = open_pdf()
    deg = int(ask_choice("Rotate clockwise by", ["90", "180", "270"], "90"))
    spec = ask_pages("Which pages?", pdf.page_count(data))
    save(ask_output(sibling(src, "_rotated")), pdf.rotate(data, deg, spec))


def t_pdf_compress():
    src, data = open_pdf()
    print(f"  Current size: {len(data) / 1024:.0f} KB")
    info("light = barely visible change · medium = good for email · strong = smallest")
    level = ask_choice("How much?", list(pdf.COMPRESS_LEVELS), "medium")
    info("Compressing...")
    out = pdf.compress(data, level)
    if out is data:
        warn("Couldn't make it smaller (it has no large images). Nothing saved.")
        return
    pct = 100 - len(out) * 100 // max(1, len(data))
    print(f"  {len(data) / 1024:.0f} KB → {len(out) / 1024:.0f} KB ({pct}% smaller)")
    save(ask_output(sibling(src, "_compressed")), out)


def t_numbers():
    src, data = open_pdf()
    pos = ask_choice("Position", ["bottom-center", "bottom-right", "bottom-left",
                                  "top-center", "top-right", "top-left"], "bottom-center")
    style = ask_choice("Style", ["1 / 10", "Page 1 of 10", "1"], "1 / 10")
    template = {"1 / 10": "{n} / {total}", "Page 1 of 10": "Page {n} of {total}",
                "1": "{n}"}[style]
    save(ask_output(sibling(src, "_numbered")), pdf.add_page_numbers(data, pos, template))


def t_watermark():
    src, data = open_pdf()
    text = ""
    while not text:
        text = ask("Watermark text", hint="e.g. COPY, DRAFT, CONFIDENTIAL")
    strength = ask_choice("Visibility", ["faint", "normal", "strong"], "normal")
    opacity = {"faint": 0.08, "normal": 0.15, "strong": 0.3}[strength]
    save(ask_output(sibling(src, "_watermarked")), pdf.watermark(data, text, opacity))


def t_lock():
    src = ask_file("PDF file", PDF)
    data = src.read_bytes()
    if pdf.is_encrypted(data):
        warn("This PDF already has a password")
        return
    pw = ask_password("New password", confirm=True)
    save(ask_output(sibling(src, "_locked")), pdf.lock(data, pw))


def t_unlock():
    src = ask_file("PDF file", PDF)
    data = src.read_bytes()
    if not pdf.is_encrypted(data):
        warn("This PDF doesn't have a password")
        return
    while True:
        try:
            out = pdf.unlock(data, ask_password("Password"))
            break
        except ValueError as e:
            warn(str(e))
    save(ask_output(sibling(src, "_unlocked")), out)


def t_info():
    _, data = open_pdf()
    print()
    for k, v in pdf.info(data).items():
        print(f"  {BOLD}{k:<13}{RESET}{v}")


def t_to_images():
    src, data = open_pdf()
    spec = ask_pages("Which pages?", pdf.page_count(data))
    fmt = ask_choice("Format", ["png", "jpg"], "png")
    dpi = {"screen": 150, "print": 300}[ask_choice("Quality", ["screen", "print"], "screen")]
    info("Rendering...")
    save_many(src, pdf.to_images(data, dpi, fmt, spec), "_images", f".{fmt}")


def t_to_text():
    src, data = open_pdf()
    text = pdf.to_text(data)
    if len(text.replace("--- Page", "").split()) < 5:
        warn("Almost no text found; this PDF is probably a scan (images only).")
    save(ask_output(src.with_suffix(".txt")), text.encode("utf-8"))


def t_img_convert():
    src = ask_file("Image file", IMG)
    fmt = ask_choice("Convert to", ["jpg", "png", "webp", "pdf", "gif", "tiff", "bmp", "ico"], "jpg")
    save(ask_output(src.with_suffix(f".{fmt}")), images.convert(src.read_bytes(), fmt))


def t_strip():
    info("Removes hidden info like GPS location, camera model and date taken.")
    src = ask_file("Image file", IMG)
    ext = ".png" if src.suffix.lower() in (".heic", ".heif") else src.suffix
    save(ask_output(sibling(src, "_clean", ext)), images.strip_metadata(src.read_bytes()))


def t_images_to_pdf():
    files = ask_files("Image", IMG)
    size = ask_choice("Page size", ["a4", "letter", "fit"], "a4")
    margin = 0 if size == "fit" else ask_int("Margin in points (0 = none)", 20, 0, 200)
    out = ask_output(files[0].parent / "images.pdf")
    save(out, pdf.from_images([f.read_bytes() for f in files], size, margin))


def t_office():
    if not documents.office_available():
        warn("Needs LibreOffice (free). macOS: brew install --cask libreoffice")
        return
    src = ask_file("Word / PowerPoint / Excel file", documents.OFFICE_EXTS)
    info("Converting with LibreOffice...")
    save(ask_output(src.with_suffix(".pdf")), documents.office_to_pdf(src.read_bytes(), src.name))


def t_text():
    src = ask_file("Text file", (".txt", ".log", ".csv", ".py", ".json", ".md"))
    mono = ask_yes("Keep exact spacing? (good for code/logs)", False)
    size = ask_choice("Page size", ["a4", "letter"], "a4")
    save(ask_output(src.with_suffix(".pdf")), documents.text_to_pdf(src.read_bytes(), size, mono))


def t_audio():
    info("Works with any size: the video is streamed from disk, never loaded into memory.")
    files = ask_files("Video (or a folder of videos)", media.VIDEO_EXTS)
    info("original = keep the audio exactly as it is (instant, no quality loss)")
    fmt = ask_choice("Audio format", ["mp3", "original", "m4a", "wav", "flac", "ogg", "opus"], "mp3")
    bitrate = "192k"
    if fmt in ("mp3", "m4a", "ogg", "opus"):
        bitrate = ask_choice("Quality", media.BITRATES, "192k")
    start = end = None
    if ask_yes("Only part of the video? (trim)", False):
        start = ask("  Start", hint="e.g. 1:30, Enter = beginning") or None
        end = ask("  End", hint="e.g. 1:02:00, Enter = end") or None
    mono = ask_yes("Mono? (smaller, fine for speech)", False)

    for i, src in enumerate(files, 1):
        ext = media.output_ext(fmt, media.probe(src)["audio_codec"])
        dst = src.with_suffix(ext)
        if len(files) == 1:
            dst = ask_output(dst)
        elif dst.exists():
            dst = sibling(src, "_audio", ext)
        label = f"[{i}/{len(files)}] {src.name}" if len(files) > 1 else src.name

        def show(frac, label=label):
            print(f"\r  {label}  {'█' * int(frac * 30):<30} {frac:>4.0%}", end="", flush=True)

        try:
            media.extract_audio(src, dst, fmt, bitrate, start, end, mono, show)
            print()
            print(f"{GREEN}✓ Saved {dst} ({dst.stat().st_size / 1024 / 1024:.1f} MB){RESET}")
        except (ValueError, RuntimeError) as e:
            print()
            warn(f"{src.name}: {e}")
            if len(files) == 1:
                return


MENU = [
    ("PDF · Organize", [
        ("Merge PDFs", "join several PDFs, choose pages from each", t_merge),
        ("Extract pages", "keep some pages (also reorders: 3,1,2)", t_extract),
        ("Delete pages", "remove some pages", t_delete),
        ("Split PDF", "into two halves or N-page chunks", t_split),
        ("Rotate pages", "turn pages 90 / 180 / 270°", t_rotate),
    ]),
    ("PDF · Edit", [
        ("Compress PDF", "make it smaller for email/uploads", t_pdf_compress),
        ("Add page numbers", "1 / 10, Page 1 of 10, ...", t_numbers),
        ("Add watermark", "diagonal COPY / DRAFT text", t_watermark),
        ("Blank header/footer", "white out a strip on every page", t_blank),
        ("Rebuild for printing", "fix PDFs that won't print", t_rebuild),
    ]),
    ("PDF · Security & export", [
        ("Lock with password", "AES-256 encryption", t_lock),
        ("Remove password", "when you know the password", t_unlock),
        ("PDF info", "pages, size, author...", t_info),
        ("PDF to images", "each page as PNG/JPG", t_to_images),
        ("PDF to text", "extract all text to .txt", t_to_text),
    ]),
    ("Images", [
        ("Images to PDF", "photos/scans into one PDF", t_images_to_pdf),
        ("Compress to size", "get under a KB limit", t_compress),
        ("Resize / passport photo", "exact pixels, crops instead of stretching", t_resize),
        ("Convert format", "HEIC/PNG/WEBP/JPG/ICO/... to another", t_img_convert),
        ("Remove metadata", "strip GPS location & camera info", t_strip),
        ("AI upscale", "optional, needs PyTorch", t_upscale),
    ]),
    ("Video & audio", [
        ("Video to audio", "MP3/M4A/WAV/... from any size video", t_audio),
    ]),
    ("Convert to PDF", [
        ("Word / PowerPoint / Excel", "optional, needs LibreOffice", t_office),
        ("EPUB ebook", "clean printable PDF", t_epub),
        ("Text file", ".txt, code, logs", t_text),
        ("Markdown", "optional, needs pandoc", t_md),
    ]),
]


def run() -> None:
    tools = [tool for _, group in MENU for tool in group]
    print(f"\n{BOLD}📄 Doc Toolkit{RESET}")
    info("Tips: drag a file into the terminal to paste its path · "
         "Enter accepts the suggestion · type 'back' to return to this menu")
    while True:
        n = 0
        for title, group in MENU:
            print(f"\n {BOLD}{title}{RESET}")
            for name, desc, _ in group:
                n += 1
                print(f"  {n:>2}) {name:<26}{DIM}{desc}{RESET}")
        print("\n   0) Quit")

        try:
            choice = input("\nChoose a number: ").strip().lower()
            if choice in ("0", "q", "quit", "exit"):
                break
            if not choice.isdigit() or not 1 <= int(choice) <= len(tools):
                warn(f"Type a number from 0 to {len(tools)}")
                continue
            name, _, fn = tools[int(choice) - 1]
            print(f"\n{BOLD}— {name} —{RESET}")
            fn()
            input(f"\n{DIM}Press Enter to go back to the menu...{RESET}")
        except (Back, KeyboardInterrupt):
            print(f"\n{DIM}Back to menu.{RESET}")
        except EOFError:
            break
        except Exception as e:  # noqa: BLE001 - keep the menu alive on any failure
            print(f"{RED}Something went wrong: {e}{RESET}")
            info("Nothing was saved. Back to the menu.")
    print("Bye!")
