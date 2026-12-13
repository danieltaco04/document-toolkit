# 📄 Document Toolkit

**25 local tools for PDFs, images and documents**, with a web interface, an interactive terminal menu and one-line commands.

Everything runs on your own computer. There are no accounts and no database, and nothing is uploaded: files are processed in memory and saved only where you choose.

> It started as a folder of one-off Python scripts I wrote for real paperwork (merging application documents, resizing a passport photo, converting ebooks). I rebuilt them into one reusable toolkit.

---

## Features

### PDF
| Tool | What it does |
|---|---|
| Merge | Combine PDFs in any order and pick pages from each (`1-3, 5`) |
| Extract pages | Keep only some pages, or reorder them (`3, 1, 2`) |
| Delete pages | Remove pages you don't need |
| Split | Into two halves or chunks of N pages |
| Rotate | Turn all or some pages 90° / 180° / 270° |
| Compress | Shrink large PDFs for email or uploads (light / medium / strong) |
| Page numbers | `1 / 10`, `Page 1 of 10`, or custom text, in six positions |
| Watermark | Diagonal text such as `DRAFT` or `CONFIDENTIAL` |
| Blank header/footer | White out a strip at the top or bottom of every page |
| Rebuild for printing | Redraw pages into a fresh PDF to fix printing problems |
| Lock / Unlock | Add or remove a password (AES-256) |
| Info | Page count, size, author and a preview |
| PDF → images | Each page as PNG or JPG at any resolution |
| PDF → text | Extract all text to a `.txt` file |

### Images
| Tool | What it does |
|---|---|
| Images → PDF | Turn photos or scans into one PDF (A4, Letter, or fit to image) |
| Compress to size | Get under a size limit, e.g. 200 KB, for upload forms |
| Resize | Exact pixel size that crops instead of stretching (passport photos) |
| Convert format | HEIC (iPhone), PNG, JPG, WEBP, GIF, TIFF, BMP, ICO, PDF |
| Remove metadata | Strip hidden GPS location and camera info from photos |
| AI upscale | Make small images bigger and sharper with Real-ESRGAN *(optional)* |

### Convert to PDF
| Tool | What it does |
|---|---|
| Word / PowerPoint / Excel | Office documents to PDF *(needs LibreOffice)* |
| EPUB | Ebook to a clean, printable PDF |
| Text | Plain text, code or logs to PDF |
| Markdown | Formatted PDF with a table of contents *(needs pandoc)* |

---

## Getting started

Requires **Python 3.10 or newer**.

```bash
git clone https://github.com/danieltaco04/document-toolkit.git
cd document-toolkit

python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Usage

### 1. Web interface

```bash
streamlit run app.py
```

Opens at <http://localhost:8501>. Pick a tool from the sidebar, upload a file and download the result.

### 2. Interactive terminal menu

```bash
python cli.py
```

Choose a tool by number and answer the questions:
- Press **Enter** to accept a suggestion.
- Drag a file into the terminal to paste its path.
- Type `back` to return to the menu.

### 3. One-line commands

```bash
python cli.py --help                      # list all commands
python cli.py merge --help                # options for one command
```

```bash
python cli.py merge a.pdf b.pdf:1 c.pdf:2-4 -o merged.pdf
python cli.py extract document.pdf --pages 5-12
python cli.py compress-pdf scan.pdf --level strong
python cli.py numbers report.pdf --format "Page {n} of {total}"
python cli.py watermark document.pdf --text DRAFT
python cli.py lock document.pdf             # prompts for the password
python cli.py images-to-pdf ./photos -o photos.pdf
python cli.py convert photo.heic --to jpg
python cli.py resize photo.jpg --width 413 --height 531
python cli.py epub book.epub --page-size a4
```

Unless you pass `-o`, results are saved next to the original file, e.g. `report.pdf` becomes `report_numbered.pdf`.

---

## Optional extras

Most tools work after `pip install -r requirements.txt`. Three need extra software; until it's installed they show setup instructions instead of running:

| Tool | Install |
|---|---|
| Word / PowerPoint / Excel → PDF | [LibreOffice](https://www.libreoffice.org/download/) · macOS: `brew install --cask libreoffice` |
| Markdown → PDF | [pandoc](https://pandoc.org/installing.html) + LaTeX · macOS: `brew install pandoc && brew install --cask basictex` |
| AI upscale | `pip install -r requirements-upscale.txt` (PyTorch, large download) |

---

## Project structure

```
toolkit/            core logic: plain functions, bytes in → bytes out
├── pdf.py          merge, split, rotate, compress, watermark, lock, to/from images...
├── images.py       convert, compress to size, resize, strip metadata
├── documents.py    Office → PDF, text → PDF
├── ebook.py        EPUB → PDF
├── markdown.py     Markdown → PDF
├── upscale.py      AI upscaling (optional)
└── pages.py        page-range parser ("1-3, 5, 8-")
app.py              web interface (Streamlit)
menu.py             interactive terminal menu
cli.py              one-line commands
```

The web interface, the menu and the commands all call the same `toolkit` functions, so each tool is written once. The functions can also be used directly:

```python
from toolkit import pdf

with open("a.pdf", "rb") as a, open("b.pdf", "rb") as b:
    merged = pdf.merge([(a.read(), None), (b.read(), "1-2")])
```

---

## Privacy

- Files are processed locally and never sent anywhere.
- The web interface only accepts connections from your own computer, and Streamlit's usage statistics are turned off.
- `.gitignore` excludes PDFs, images and ebooks so personal documents can't be committed by accident.

## Built with

[pypdf](https://github.com/py-pdf/pypdf) · [PyMuPDF](https://github.com/pymupdf/PyMuPDF) · [Pillow](https://python-pillow.org/) · [pillow-heif](https://github.com/bigcat88/pillow_heif) · [EbookLib](https://github.com/aerkalov/ebooklib) · [ReportLab](https://www.reportlab.com/) · [Streamlit](https://streamlit.io/)
