"""Image operations: convert formats, compress to a size, resize, strip metadata."""

import io

from PIL import Image, ImageOps

try:  # iPhone photos (.heic) — optional but included in requirements.txt
    from pillow_heif import register_heif_opener
    register_heif_opener()
    HEIC = True
except ImportError:
    HEIC = False

INPUT_EXTS = (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".tif", ".tiff",
              ".ico") + ((".heic", ".heif") if HEIC else ())
FORMATS = {"jpg": "JPEG", "png": "PNG", "webp": "WEBP", "pdf": "PDF",
           "bmp": "BMP", "tiff": "TIFF", "gif": "GIF", "ico": "ICO"}


def open_image(data: bytes) -> Image.Image:
    img = Image.open(io.BytesIO(data))
    fmt = img.format
    img = ImageOps.exif_transpose(img)  # respect phone-camera rotation
    img.format = fmt
    return img


def needs_rotation(data: bytes) -> bool:
    """True if the file relies on an EXIF tag to display the right way up."""
    return Image.open(io.BytesIO(data)).getexif().get(0x0112, 1) != 1


def _flatten(img: Image.Image) -> Image.Image:
    """Put transparent images on white (JPEG/PDF can't store transparency)."""
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        bg = Image.new("RGB", img.size, (255, 255, 255))
        bg.paste(img, mask=img.split()[-1])
        return bg
    return img.convert("RGB") if img.mode not in ("RGB", "L") else img


def _jpeg_bytes(img: Image.Image, quality: int = 92) -> bytes:
    buf = io.BytesIO()
    _flatten(img).save(buf, format="JPEG", quality=quality, optimize=True,
                       progressive=True, subsampling=2)
    return buf.getvalue()


def to_jpeg(data: bytes, quality: int = 92) -> bytes:
    return _jpeg_bytes(open_image(data), quality)


def convert(data: bytes, fmt: str = "jpg", quality: int = 92) -> bytes:
    """Convert to jpg, png, webp, pdf, bmp, tiff, gif or ico."""
    fmt = fmt.lower().lstrip(".").replace("jpeg", "jpg")
    if fmt not in FORMATS:
        raise ValueError(f"Unsupported format '{fmt}'. Use: {', '.join(FORMATS)}")
    img = open_image(data)
    buf = io.BytesIO()
    if fmt == "jpg":
        return _jpeg_bytes(img, quality)
    if fmt in ("pdf", "bmp"):
        img = _flatten(img)
    if fmt == "ico":
        img.thumbnail((256, 256))
    kwargs = {"quality": quality} if fmt == "webp" else {}
    img.save(buf, format=FORMATS[fmt], **kwargs)
    return buf.getvalue()


def strip_metadata(data: bytes) -> bytes:
    """Remove EXIF/GPS/camera info. Keeps the same format and orientation."""
    img = open_image(data)
    fmt = img.format or "PNG"
    clean = img.copy()
    # Drop EXIF, GPS, comments, etc.; keep only what's needed to draw it
    clean.info = {k: v for k, v in img.info.items() if k == "transparency"}
    buf = io.BytesIO()
    if fmt == "JPEG":
        _flatten(clean).save(buf, format="JPEG", quality=95, optimize=True)
    else:
        if fmt not in ("PNG", "WEBP", "GIF", "TIFF", "BMP"):
            fmt = "PNG"  # e.g. HEIC -> PNG
        clean.save(buf, format=fmt)
    return buf.getvalue()


def compress_to_target(
    data: bytes,
    target_kb: int = 200,
    min_quality: int = 20,
    max_quality: int = 95,
    min_width: int = 320,
    downscale_step: float = 0.9,
) -> tuple[bytes, bool]:
    """Shrink an image to at most `target_kb` kilobytes.

    First binary-searches JPEG quality; if that is not enough, scales the
    image down step by step. Returns (jpeg_bytes, reached_target).
    """
    target = target_kb * 1024
    img = open_image(data)

    def best_quality(im):
        lo, hi, best = min_quality, max_quality, None
        while lo <= hi:
            mid = (lo + hi) // 2
            out = _jpeg_bytes(im, mid)
            if len(out) <= target:
                best, lo = out, mid + 1
            else:
                hi = mid - 1
        return best

    out = best_quality(img)
    while out is None and img.width > min_width:
        w = max(min_width, int(img.width * downscale_step))
        h = max(1, round(img.height * w / img.width))
        img = img.resize((w, h), Image.LANCZOS)
        out = best_quality(img)

    if out is not None:
        return out, True
    return _jpeg_bytes(img, min_quality), False


def resize(data: bytes, width: int, height: int, crop: bool = True) -> bytes:
    """Resize to an exact size (e.g. 413x531 for a passport photo).

    crop=True  -> centre-crop to the target aspect ratio first (no stretching)
    crop=False -> stretch to fit
    """
    img = open_image(data)
    if crop:
        img = ImageOps.fit(img, (width, height), Image.LANCZOS)
    else:
        img = img.resize((width, height), Image.LANCZOS)
    return _jpeg_bytes(img)
