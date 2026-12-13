# 📄 Doc Toolkit

A small, **fully local** toolbox for the boring document chores I kept running into: merging PDFs for applications, pulling a few pages out of a long rulebook, shrinking a photo under an upload limit, cropping a passport photo, and turning EPUBs into printable PDFs.

It started as a folder of one-off scripts with hardcoded filenames. I turned it into a reusable library with a **web UI** and a **command-line tool**. No accounts, no database, no uploads: files are processed in memory on your own machine.

## Features

**25 tools**, available from a web UI, an interactive terminal menu, or one-line commands.

| Area | Tools |
|---|---|
| **PDF · Organize** | Merge (pick pages from each file) · Extract / reorder pages · Delete pages · Split · Rotate |
| **PDF · Edit** | Compress (3 levels) · Page numbers · Watermark · Blank out a header/footer strip · Rebuild for printing |
| **PDF · Security & export** | Lock with password (AES-256) · Unlock · Info · PDF → images · PDF → text |
| **Images** | Images → PDF · Compress to a KB limit · Resize / passport photo (crops, never stretches) · Convert format (HEIC, PNG, WEBP, JPG, GIF, TIFF, BMP, ICO, PDF) · Remove EXIF/GPS metadata · AI upscale *(optional)* |
| **Convert to PDF** | Word / PowerPoint / Excel *(needs LibreOffice)* · EPUB ebook · Text / code · Markdown *(needs pandoc)* |

## Quick start

Requires **Python 3.10+**.

```bash
git clone https://github.com/<your-username>/doc-toolkit.git
cd doc-toolkit

python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### Web UI

```bash
streamlit run app.py
```

Opens at <http://localhost:8501>.

### Interactive terminal menu

```bash
python cli.py
```

Pick a tool by number and answer the questions. You can drag a file from Finder/Explorer into the terminal to paste its path.

### Direct commands (for scripting)

```bash
python cli.py --help

python cli.py merge cover.pdf statement.pdf:1 appendix.pdf:2-4 -o application.pdf
python cli.py extract rules.pdf --pages 17-35
python cli.py compress-pdf scan.pdf --level strong
python cli.py numbers report.pdf --format "Page {n} of {total}"
python cli.py watermark contract.pdf --text DRAFT
python cli.py lock statement.pdf --password "s3cret"
python cli.py images-to-pdf ~/Desktop/scans/ -o scans.pdf
python cli.py convert IMG_0001.heic --to jpg
python cli.py strip photo.jpg
python cli.py resize id.jpg --width 413 --height 531
python cli.py epub book.epub --page-size a4
```

### Optional extras

- **Word / PowerPoint / Excel → PDF** needs [LibreOffice](https://www.libreoffice.org/download/) (free):
  macOS: `brew install --cask libreoffice`
- **Markdown → PDF** needs [pandoc](https://pandoc.org/installing.html) and a LaTeX engine:
  - macOS: `brew install pandoc && brew install --cask basictex`
  - Windows: install pandoc and [MiKTeX](https://miktex.org/)
- **AI upscale** needs PyTorch (large download): `pip install -r requirements-upscale.txt`.
  The tool appears in the web UI automatically once installed.

## Project structure

```
toolkit/          the actual logic: pure functions, bytes in → bytes out
  pdf.py          merge, extract, delete, split, rotate, compress, page numbers,
                  watermark, lock/unlock, info, to/from images, to text
  images.py       convert, compress_to_target, resize, strip_metadata
  documents.py    office_to_pdf (LibreOffice), text_to_pdf
  ebook.py        epub_to_pdf
  markdown.py     markdown_to_pdf (pandoc)
  upscale.py      Real-ESRGAN (optional)
  pages.py        "1-3, 5, 8-" page-range parser
app.py            Streamlit web UI
menu.py           interactive terminal menu
cli.py            one-line commands (opens the menu when run with no arguments)
```

Because every function takes and returns `bytes`, the same code powers both the CLI and the web UI, and it's easy to reuse elsewhere:

```python
from toolkit import pdf
merged = pdf.merge([(open("a.pdf", "rb").read(), None),
                    (open("b.pdf", "rb").read(), "1-2")])
```

## Built with

[pypdf](https://github.com/py-pdf/pypdf) · [PyMuPDF](https://github.com/pymupdf/PyMuPDF) · [Pillow](https://python-pillow.org/) · [EbookLib](https://github.com/aerkalov/ebooklib) · [ReportLab](https://www.reportlab.com/) · [Streamlit](https://streamlit.io/)

## Privacy

Nothing is stored or sent anywhere. The `.gitignore` excludes all PDFs, images and ebooks so personal documents can't be committed by accident.
