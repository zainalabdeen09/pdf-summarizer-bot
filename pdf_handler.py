import pdfplumber
import os
import tempfile


def extract_text_from_pdf(pdf_path: str) -> str:
    full_text = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            text = page.extract_text()
            if text:
                full_text.append(text)
    return "\n\n".join(full_text)


def get_pdf_info(pdf_path: str) -> dict:
    with pdfplumber.open(pdf_path) as pdf:
        return {
            "pages": len(pdf.pages),
            "size_mb": os.path.getsize(pdf_path) / (1024 * 1024),
        }
