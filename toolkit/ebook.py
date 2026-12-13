"""EPUB -> clean, readable PDF."""

import io
import os
import re
import tempfile
from xml.sax.saxutils import escape

import ebooklib
from bs4 import BeautifulSoup
from ebooklib import epub
from reportlab.lib import enums
from reportlab.lib.pagesizes import A4, letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate

PAGE_SIZES = {"letter": letter, "a4": A4}


def clean_text(text: str, fix_letter_spacing: bool = True) -> str:
    text = text.replace("\xa0", " ")
    text = re.sub(r"\s+", " ", text)              # collapse whitespace
    text = re.sub(r"\s+([.,;:!?])", r"\1", text)  # no space before punctuation
    if fix_letter_spacing:
        # "w o r d" -> "word" (some EPUBs space out every letter)
        text = re.sub(
            r"(?:\b\w\b\s+){3,}\b\w\b",
            lambda m: m.group(0).replace(" ", ""),
            text,
        )
    return text.strip()


def _extract(epub_bytes: bytes, fix_letter_spacing: bool):
    # ebooklib only reads from a path, so write to a temp file first
    with tempfile.NamedTemporaryFile(suffix=".epub", delete=False) as tmp:
        tmp.write(epub_bytes)
        path = tmp.name
    try:
        book = epub.read_epub(path)
    finally:
        os.unlink(path)

    content = []
    for item in book.get_items():
        if item.get_type() != ebooklib.ITEM_DOCUMENT:
            continue
        soup = BeautifulSoup(item.get_content(), "html.parser")
        for tag in soup(["script", "style"]):
            tag.decompose()

        title = ""
        heading = soup.find(["h1", "h2"])
        if heading:
            title = clean_text(heading.get_text(" "), fix_letter_spacing)
            if title:
                content.append(("title", title))

        # Only leaf-ish blocks, so nested <div><p> isn't printed twice
        for block in soup.find_all(["p", "blockquote", "li", "div"]):
            if block.find(["p", "div", "blockquote", "li"]):
                continue
            text = clean_text(block.get_text(" "), fix_letter_spacing)
            if len(text) < 2 or text == title:
                continue
            content.append(("paragraph", text))
    return content


def epub_to_pdf(
    epub_bytes: bytes,
    page_size: str = "letter",
    fix_letter_spacing: bool = True,
    new_page_per_chapter: bool = True,
) -> bytes:
    content = _extract(epub_bytes, fix_letter_spacing)

    sheet = getSampleStyleSheet()
    title_style = sheet["Heading1"]
    title_style.alignment = enums.TA_CENTER
    title_style.spaceBefore, title_style.spaceAfter = 25, 20
    body_style = sheet["BodyText"]
    body_style.leading, body_style.spaceAfter = 18, 10
    body_style.alignment = enums.TA_JUSTIFY

    story, first = [], True
    for kind, text in content:
        # reportlab treats text as mini-HTML; escape &, <, > so it can't crash
        safe = escape(text)
        if kind == "title":
            if new_page_per_chapter and not first:
                story.append(PageBreak())
            story.append(Paragraph(safe, title_style))
            first = False
        else:
            story.append(Paragraph(safe, body_style))

    if not story:
        raise ValueError("No readable text found in this EPUB")

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=PAGE_SIZES[page_size],
                            leftMargin=50, rightMargin=50,
                            topMargin=50, bottomMargin=50)
    doc.build(story)
    return buf.getvalue()
