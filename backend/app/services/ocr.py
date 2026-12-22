import io

import pytesseract
from PIL import Image, ImageOps

MAX_PDF_PAGES = 3
LANGUAGES = "eng+tam"  # certificates in Tamil Nadu are often bilingual


def _ocr_image(image, scores):
    image = ImageOps.grayscale(ImageOps.exif_transpose(image))
    if image.width < 1500:  # Tesseract is much more accurate on larger text
        scale = 1500 / image.width
        image = image.resize((1500, int(image.height * scale)))
    words = pytesseract.image_to_data(image, lang=LANGUAGES, output_type=pytesseract.Output.DICT)
    scores += [float(c) for c, w in zip(words["conf"], words["text"]) if w.strip() and float(c) >= 0]
    return pytesseract.image_to_string(image, lang=LANGUAGES)


def read_text(data: bytes, is_pdf: bool):
    """Returns (text, confidence 0-100)."""
    scores = []
    if not is_pdf:
        text = _ocr_image(Image.open(io.BytesIO(data)), scores)
    else:
        import fitz  # PyMuPDF

        pages = []
        with fitz.open(stream=data, filetype="pdf") as doc:
            for i, page in enumerate(doc):
                if i >= MAX_PDF_PAGES:
                    break
                page_text = page.get_text().strip()
                if len(page_text) < 30:  # scanned page: render it and OCR
                    pix = page.get_pixmap(dpi=200)
                    page_text = _ocr_image(Image.open(io.BytesIO(pix.tobytes("png"))), scores)
                pages.append(page_text)
        text = "\n".join(pages)
    if not text.strip():
        raise ValueError("No readable text")
    return text, round(sum(scores) / len(scores)) if scores else 100
