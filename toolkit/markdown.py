"""Markdown -> PDF using pandoc + XeLaTeX (both must be installed separately)."""

import shutil
import subprocess
import tempfile
from pathlib import Path


def is_available() -> bool:
    return shutil.which("pandoc") is not None and shutil.which("xelatex") is not None


def markdown_to_pdf(
    md_bytes: bytes,
    toc: bool = True,
    number_sections: bool = True,
    main_font: str | None = None,
    font_size: str = "11pt",
) -> bytes:
    if not is_available():
        raise RuntimeError(
            "pandoc and xelatex are required. macOS: `brew install pandoc` and "
            "`brew install --cask basictex`; Windows: install pandoc + MiKTeX."
        )

    with tempfile.TemporaryDirectory() as tmp:
        src, out = Path(tmp) / "input.md", Path(tmp) / "output.pdf"
        src.write_bytes(md_bytes)
        cmd = [
            "pandoc", str(src), "-o", str(out), "--standalone",
            "--pdf-engine=xelatex",
            "-V", "geometry:margin=1in",
            "-V", f"fontsize={font_size}",
            "-V", "linestretch=1.15",
            "-V", "colorlinks=true",
            "--highlight-style=tango",
        ]
        if toc:
            cmd.append("--toc")
        if number_sections:
            cmd.append("--number-sections")
        if main_font:
            cmd += ["-V", f"mainfont={main_font}"]

        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            raise RuntimeError(f"pandoc failed:\n{result.stderr}")
        return out.read_bytes()
