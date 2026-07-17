import fitz
import os


def extract_text_from_pdf(pdf_path: str) -> str:
    doc = fitz.open(pdf_path)
    full_text = []

    for page in doc:
        text = page.get_text("text")
        if text and text.strip():
            full_text.append(text.strip())

    if not full_text or _is_mostly_headers("\n\n".join(full_text)):
        full_text = []
        for i, page in enumerate(doc):
            pix = page.get_pixmap(dpi=200)
            img_path = pdf_path.replace(".pdf", f"_page_{i}.png")
            pix.save(img_path)
            full_text.append(f"[PAGE_IMAGE:{img_path}]")

    doc.close()
    return "\n\n".join(full_text)


def extract_page_images(pdf_path: str) -> list[str]:
    doc = fitz.open(pdf_path)
    img_paths = []
    for i, page in enumerate(doc):
        pix = page.get_pixmap(dpi=200)
        img_path = pdf_path.replace(".pdf", f"_page_{i}.png")
        pix.save(img_path)
        img_paths.append(img_path)
    doc.close()
    return img_paths


def get_pdf_info(pdf_path: str) -> dict:
    doc = fitz.open(pdf_path)
    info = {
        "pages": len(doc),
        "size_mb": os.path.getsize(pdf_path) / (1024 * 1024),
    }
    doc.close()
    return info


def _is_mostly_headers(text: str) -> bool:
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    if len(lines) < 5:
        return True
    short_lines = sum(1 for l in lines if len(l) < 40)
    return short_lines / len(lines) > 0.8
