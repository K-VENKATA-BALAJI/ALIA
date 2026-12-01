"""PDF text extraction with an OCR fallback for scanned pages."""

import logging
import re
from dataclasses import dataclass, field
from functools import lru_cache

import pymupdf

log = logging.getLogger(__name__)

# Tesseract language codes offered in the UI.
SUPPORTED_LANGUAGES: dict[str, str] = {
    "eng": "English",
    "hin": "Hindi",
    "tel": "Telugu",
    "tam": "Tamil",
    "kan": "Kannada",
    "mal": "Malayalam",
    "mar": "Marathi",
    "ben": "Bengali",
    "guj": "Gujarati",
}

# A page with fewer characters than this is treated as scanned and sent to OCR.
_MIN_TEXT_CHARS = 30


class PdfError(Exception):
    """The PDF cannot be processed. The message is safe to show to users."""


@dataclass
class ExtractedPdf:
    pages: list[str]
    ocr_pages: list[int] = field(default_factory=list)


def is_pdf(data: bytes) -> bool:
    return b"%PDF-" in data[:1024]


@lru_cache
def _tesseract_languages() -> frozenset[str]:
    try:
        import pytesseract

        return frozenset(pytesseract.get_languages(config=""))
    except Exception:
        return frozenset()


def ocr_available() -> bool:
    return "eng" in _tesseract_languages()


def _ocr_lang(language: str) -> str:
    installed = _tesseract_languages()
    if language != "eng" and language in installed:
        return f"{language}+eng"  # Indian court papers frequently mix scripts.
    return "eng"


_MULTI_BLANK_RE = re.compile(r"\n{3,}")
_TRAILING_SPACE_RE = re.compile(r"[ \t]+\n")


def _normalise(text: str) -> str:
    text = text.replace("\x00", "").replace("\r\n", "\n")
    text = _TRAILING_SPACE_RE.sub("\n", text)
    return _MULTI_BLANK_RE.sub("\n\n", text).strip()


def _ocr_page(page: "pymupdf.Page", language: str, dpi: int) -> str:
    import pytesseract
    from PIL import Image

    pix = page.get_pixmap(dpi=dpi)
    image = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    return pytesseract.image_to_string(image, lang=_ocr_lang(language), config="--psm 3")


def extract_pdf(data: bytes, *, language: str, max_pages: int, ocr_enabled: bool, ocr_dpi: int) -> ExtractedPdf:
    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
    except Exception:
        raise PdfError("This file could not be read as a PDF. It may be damaged.") from None

    with doc:
        if doc.needs_pass:
            raise PdfError("This PDF is password-protected. Please upload an unlocked copy.")
        if doc.page_count == 0:
            raise PdfError("This PDF has no pages.")
        if doc.page_count > max_pages:
            raise PdfError(f"This PDF has {doc.page_count} pages; the limit is {max_pages}. Please split it.")

        can_ocr = ocr_enabled and ocr_available()
        pages: list[str] = []
        ocr_pages: list[int] = []
        for number, page in enumerate(doc, start=1):
            text = page.get_text("text", sort=True)
            if len(text.strip()) < _MIN_TEXT_CHARS and can_ocr:
                try:
                    text = _ocr_page(page, language, ocr_dpi)
                    ocr_pages.append(number)
                except Exception as exc:
                    log.warning("OCR failed on page %d: %s", number, type(exc).__name__)
            pages.append(_normalise(text))

    if not any(pages):
        hint = "" if can_ocr else " It looks scanned, and OCR is not available on this server."
        raise PdfError("No readable text was found in this PDF." + hint)
    return ExtractedPdf(pages=pages, ocr_pages=ocr_pages)
