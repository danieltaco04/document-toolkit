"""Office documents and plain text -> PDF."""

import io
import shutil
import subprocess
import tempfile
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib.pagesizes import A4, letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, Preformatted, SimpleDocTemplate, Spacer

OFFICE_EXTS = (".docx", ".doc", ".odt", ".rtf", ".pptx", ".ppt", ".odp",
               ".xlsx", ".xls", ".ods")
_SOFFICE_PATHS = ["soffice", "libreoffice",
                  "/Applications/LibreOffice.app/Contents/MacOS/soffice",
                  r"C:\Program Files\LibreOffice\program\soffice.exe"]


def _soffice() -> str | None:
    for candidate in _SOFFICE_PATHS:
        found = shutil.which(candidate) or (candidate if Path(candidate).is_file() else None)
        if found:
            return found
    return None


def office_available() -> bool:
    return _soffice() is not None


def office_to_pdf(data: bytes, filename: str) -> bytes:
    """Word / PowerPoint / Excel / OpenDocument -> PDF using LibreOffice."""
    soffice = _soffice()
    if not soffice:
        raise RuntimeError("LibreOffice is required. macOS: brew install --cask libreoffice; "
                           "Windows: https://www.libreoffice.org/download/")
    ext = Path(filename).suffix.lower()
    if ext not in OFFICE_EXTS:
        raise ValueError(f"Unsupported file type {ext}")
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / f"input{ext}"
        src.write_bytes(data)
        result = subprocess.run(
            [soffice, "--headless", "--convert-to", "pdf", "--outdir", tmp, str(src)],
            capture_output=True, text=True, timeout=300)
        out = Path(tmp) / "input.pdf"
        if not out.exists():
            raise RuntimeError(f"LibreOffice failed: {result.stderr or result.stdout}")
        return out.read_bytes()


def text_to_pdf(data: bytes, page_size: str = "a4", monospace: bool = False) -> bytes:
    """Plain .txt -> PDF. monospace=True keeps exact spacing (code, logs)."""
    text = data.decode("utf-8", errors="replace").replace("\r\n", "\n")
    sheet = getSampleStyleSheet()
    story = []
    if monospace:
        story.append(Preformatted(text, sheet["Code"]))
    else:
        body = sheet["BodyText"]
        body.leading = 16
        for para in text.split("\n\n"):
            if para.strip():
                story.append(Paragraph(escape(para).replace("\n", "<br/>"), body))
                story.append(Spacer(1, 6))
    if not story:
        raise ValueError("The file is empty")
    buf = io.BytesIO()
    SimpleDocTemplate(buf, pagesize={"a4": A4, "letter": letter}[page_size],
                      leftMargin=50, rightMargin=50, topMargin=50,
                      bottomMargin=50).build(story)
    return buf.getvalue()
