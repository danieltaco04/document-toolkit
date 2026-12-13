# 📄 Document Toolkit

26 local tools for PDFs, images, documents and video, usable from a **web interface**, an **interactive terminal menu** or **one-line commands**.

Everything runs on your own computer: there are no accounts, no database and no uploads.

## Features

| | Tool | What it does |
|---|---|---|
| **PDF** | Merge | Combine PDFs and pick pages from each (`1-3, 5`) |
| | Extract / Delete pages | Keep, remove or reorder pages (`3, 1, 2`) |
| | Split | Into two halves or N-page chunks |
| | Rotate | 90° / 180° / 270°, all or selected pages |
| | Compress | Shrink for email or uploads (light / medium / strong) |
| | Page numbers | `1 / 10`, `Page 1 of 10` or custom text, six positions |
| | Watermark | Diagonal text such as `DRAFT` |
| | Blank header/footer | White out a strip at the top or bottom of every page |
| | Rebuild | Redraw pages into a fresh PDF to fix printing problems |
| | Lock / Unlock | Add or remove a password (AES-256) |
| | Info | Pages, size, author and a preview |
| | PDF → images / text | Pages as PNG or JPG at any DPI, or all text as `.txt` |
| **Images** | Images → PDF | Photos or scans into one PDF (A4, Letter or fit to image) |
| | Compress to size | Get under a limit, e.g. 200 KB, for upload forms |
| | Resize | Exact pixels that crop instead of stretching (e.g. passport photos) |
| | Convert | HEIC, PNG, JPG, WEBP, GIF, TIFF, BMP, ICO, PDF |
| | Remove metadata | Strip GPS location and camera info |
| | AI upscale | Real-ESRGAN 2× / 4× / 8× *(optional)* |
| **Video** | Video → audio | MP3, M4A, WAV, FLAC, OGG or Opus from videos of **any size**, with trim, mono, quality and whole-folder options |
| **To PDF** | Word / PowerPoint / Excel | Office documents *(needs LibreOffice)* |
| | EPUB | Ebook to a clean, printable PDF |
| | Text | Plain text, code or logs |
| | Markdown | With a table of contents *(needs pandoc)* |

## Getting started

Requires Python 3.10+.

```bash
git clone https://github.com/danieltaco04/document-toolkit.git
cd document-toolkit
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Usage

| Mode | Command | Notes |
|---|---|---|
| Web interface | `streamlit run app.py` | Opens <http://localhost:8501> |
| Terminal menu | `python cli.py` | Enter accepts suggestions, drag files in to paste paths, `back` returns |
| Commands | `python cli.py <command>` | `python cli.py --help` lists all of them |

Command examples:

```bash
python cli.py merge a.pdf b.pdf:1 c.pdf:2-4 -o merged.pdf
python cli.py extract document.pdf --pages 5-12
python cli.py compress-pdf scan.pdf --level strong
python cli.py numbers report.pdf --format "Page {n} of {total}"
python cli.py lock document.pdf                 # prompts for the password
python cli.py images-to-pdf ./photos -o photos.pdf
python cli.py convert photo.heic --to jpg
python cli.py audio movie.mp4 --start 1:30 --end 5:00
python cli.py audio ./videos --format original  # whole folder, lossless copy
```

Results are saved next to the original (`report.pdf` → `report_numbered.pdf`) unless you pass `-o`.

<details>
<summary><b>Audio quality guide</b></summary>

| Format | Use for |
|---|---|
| `original` | Best quality: copies the audio track exactly, in seconds |
| `mp3` 192k | Music; 256k–320k only if the source is high quality |
| `mp3` 96–128k + mono | Speech, lectures, podcasts |
| `flac` / `wav` | Lossless, for editing (large files) |

Converting can't add quality the video doesn't have.
</details>

## Optional extras

These three tools show setup instructions until their extra software is installed:

- **Office → PDF:** [LibreOffice](https://www.libreoffice.org/download/) (`brew install --cask libreoffice`)
- **Markdown → PDF:** [pandoc](https://pandoc.org/installing.html) + LaTeX (`brew install pandoc && brew install --cask basictex`)
- **AI upscale:** `pip install -r requirements-upscale.txt` (PyTorch, large download)

## Project structure

```
toolkit/          core logic shared by all three interfaces
  pdf.py          PDF tools
  images.py       image tools
  media.py        video → audio (ffmpeg via imageio-ffmpeg, streams any size)
  documents.py    Office and text → PDF
  ebook.py        EPUB → PDF
  markdown.py     Markdown → PDF
  upscale.py      AI upscaling
  pages.py        page-range parser ("1-3, 5, 8-")
app.py            web interface (Streamlit)
menu.py           terminal menu
cli.py            commands
```

## Privacy

Files never leave your computer. The web interface only accepts connections from your own computer, Streamlit's usage statistics are turned off, and `.gitignore` blocks PDFs, images and ebooks from being committed.

## Built with

[pypdf](https://github.com/py-pdf/pypdf) · [PyMuPDF](https://github.com/pymupdf/PyMuPDF) · [Pillow](https://python-pillow.org/) · [pillow-heif](https://github.com/bigcat88/pillow_heif) · [EbookLib](https://github.com/aerkalov/ebooklib) · [ReportLab](https://www.reportlab.com/) · [Streamlit](https://streamlit.io/) · [FFmpeg](https://ffmpeg.org/) via [imageio-ffmpeg](https://github.com/imageio/imageio-ffmpeg)
