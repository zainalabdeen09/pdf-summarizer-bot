import os
import re
import arabic_reshaper
from bidi.algorithm import get_display
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT, TA_LEFT
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

ARABIC_FONT = None
ENGLISH_FONT = "Helvetica"
ENGLISH_FONT_BOLD = "Helvetica-Bold"

FONT_DIR = os.path.join(os.path.dirname(__file__), "fonts")


def _register_fonts():
    global ARABIC_FONT
    noto_path = os.path.join(FONT_DIR, "NotoSansArabic.ttf")
    if os.path.exists(noto_path):
        try:
            pdfmetrics.registerFont(TTFont("NotoArabic", noto_path))
            ARABIC_FONT = "NotoArabic"
            return
        except Exception:
            pass
    for path in [
        "C:/Windows/Fonts/tahoma.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/calibri.ttf",
    ]:
        if os.path.exists(path):
            try:
                pdfmetrics.registerFont(TTFont("ArabicFont", path))
                ARABIC_FONT = "ArabicFont"
                return
            except Exception:
                continue
    ARABIC_FONT = ENGLISH_FONT


_register_fonts()


def _reshape_arabic(text):
    reshaped = arabic_reshaper.reshape(text)
    return get_display(reshaped)


def _process_line(line, is_arabic):
    if is_arabic:
        line = _reshape_arabic(line)
    line = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', line)
    line = re.sub(r'\*(.+?)\*', r'<i>\1</i>', line)
    return line


def _get_styles(is_arabic):
    styles = getSampleStyleSheet()
    font = ARABIC_FONT if is_arabic else ENGLISH_FONT
    font_bold = ARABIC_FONT if is_arabic else ENGLISH_FONT_BOLD
    alignment = TA_RIGHT if is_arabic else TA_LEFT

    return {
        "title": ParagraphStyle(
            "CustomTitle",
            parent=styles["Title"],
            fontName=font_bold,
            fontSize=20,
            alignment=TA_CENTER,
            spaceAfter=12,
            spaceBefore=8,
            textColor=colors.HexColor("#1a237e"),
            leading=28,
        ),
        "subtitle": ParagraphStyle(
            "CustomSubtitle",
            parent=styles["Normal"],
            fontName=font,
            fontSize=11,
            alignment=TA_CENTER,
            spaceAfter=20,
            textColor=colors.HexColor("#757575"),
        ),
        "heading": ParagraphStyle(
            "CustomHeading",
            parent=styles["Heading2"],
            fontName=font_bold,
            fontSize=14,
            alignment=alignment,
            spaceBefore=18,
            spaceAfter=8,
            textColor=colors.HexColor("#1565c0"),
            leading=20,
        ),
        "body": ParagraphStyle(
            "CustomBody",
            parent=styles["Normal"],
            fontName=font,
            fontSize=11,
            alignment=alignment,
            spaceBefore=3,
            spaceAfter=3,
            leading=18,
            textColor=colors.HexColor("#212121"),
        ),
        "bullet": ParagraphStyle(
            "CustomBullet",
            parent=styles["Normal"],
            fontName=font,
            fontSize=11,
            alignment=alignment,
            leftIndent=24,
            spaceBefore=2,
            spaceAfter=2,
            leading=16,
            textColor=colors.HexColor("#333333"),
        ),
        "question": ParagraphStyle(
            "CustomQuestion",
            parent=styles["Normal"],
            fontName=font_bold,
            fontSize=11,
            alignment=alignment,
            spaceBefore=12,
            spaceAfter=4,
            textColor=colors.HexColor("#1a237e"),
            leading=16,
        ),
        "option": ParagraphStyle(
            "CustomOption",
            parent=styles["Normal"],
            fontName=font,
            fontSize=10,
            alignment=alignment,
            leftIndent=20,
            spaceBefore=2,
            spaceAfter=2,
            leading=14,
        ),
        "answer": ParagraphStyle(
            "CustomAnswer",
            parent=styles["Normal"],
            fontName=font_bold,
            fontSize=10,
            alignment=alignment,
            leftIndent=20,
            spaceBefore=4,
            spaceAfter=10,
            textColor=colors.HexColor("#2e7d32"),
        ),
    }


def _parse_mcq_text(text):
    questions = []
    q_pattern = re.compile(r"Q\d+[:\.]\s*(.+?)(?=Q\d+[:\.]|$)", re.DOTALL | re.IGNORECASE)
    q_matches = q_pattern.findall(text)

    for q_text in q_matches:
        lines = [l.strip() for l in q_text.strip().split("\n") if l.strip()]
        if not lines:
            continue

        question = {"question": lines[0], "options": [], "answer": ""}
        for line in lines[1:]:
            if re.match(r"(?i)^answer\s*:", line):
                question["answer"] = re.split(r":", line, maxsplit=1)[1].strip()
            elif re.match(r"^[A-D][\)\.]", line, re.IGNORECASE):
                question["options"].append(line)

        if question["options"]:
            questions.append(question)

    return questions


def _format_summary_content(text, styles, is_arabic):
    elements = []
    lines = text.split("\n")
    in_table = False
    table_rows = []

    for line in lines:
        raw = line.strip()
        if not raw:
            if in_table and table_rows:
                t = Table(table_rows, colWidths=[460 // max(len(table_rows[0]), 1)] * max(len(table_rows[0]), 1))
                t.setStyle(TableStyle([
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1565c0")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, -1), styles["body"].fontName),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#bbdefb")),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#e3f2fd")]),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                ]))
                elements.append(t)
                elements.append(Spacer(1, 8))
                table_rows = []
                in_table = False
            elements.append(Spacer(1, 4))
            continue

        if raw.startswith("|"):
            parts = [c.strip() for c in raw.split("|") if c.strip()]
            if parts and not all(c.startswith("-") for c in parts):
                in_table = True
                processed = [_process_line(p, is_arabic) for p in parts]
                table_rows.append(processed)
                continue
            else:
                if in_table and table_rows:
                    t = Table(table_rows, colWidths=[460 // max(len(table_rows[0]), 1)] * max(len(table_rows[0]), 1))
                    t.setStyle(TableStyle([
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1565c0")),
                        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                        ("FONTNAME", (0, 0), (-1, -1), styles["body"].fontName),
                        ("FONTSIZE", (0, 0), (-1, -1), 9),
                        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#bbdefb")),
                        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#e3f2fd")]),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                        ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ]))
                    elements.append(t)
                    elements.append(Spacer(1, 8))
                    table_rows = []
                    in_table = False
                continue

        if in_table and table_rows:
            t = Table(table_rows, colWidths=[460 // max(len(table_rows[0]), 1)] * max(len(table_rows[0]), 1))
            t.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1565c0")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, -1), styles["body"].fontName),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#bbdefb")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#e3f2fd")]),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
            ]))
            elements.append(t)
            elements.append(Spacer(1, 8))
            table_rows = []
            in_table = False

        processed = _process_line(raw, is_arabic)

        if re.match(r"^#{1,3}\s+", processed):
            clean = re.sub(r"^#{1,3}\s+", "", processed)
            if re.match(r"^#{3}\s+", raw):
                elements.append(Paragraph(clean, styles["heading"]))
                elements.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#1565c0"), spaceAfter=4))
            else:
                elements.append(Paragraph(clean, styles["heading"]))
        elif raw.startswith("- ") or raw.startswith("* ") or re.match(r"^\d+[\.\)]\s+", raw):
            bullet_text = re.sub(r"^[-\*]\s+|^(\d+[\.\)])\s+", r"\1 ", processed)
            elements.append(Paragraph(bullet_text, styles["bullet"]))
        elif re.match(r"^->\s+", raw) or re.match(r"^\+\s+", raw):
            arrow_text = re.sub(r"^->\s+|^\+\s+", "▸ ", processed)
            elements.append(Paragraph(arrow_text, styles["bullet"]))
        else:
            elements.append(Paragraph(processed, styles["body"]))

    if in_table and table_rows:
        t = Table(table_rows, colWidths=[460 // max(len(table_rows[0]), 1)] * max(len(table_rows[0]), 1))
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1565c0")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, -1), styles["body"].fontName),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#bbdefb")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#e3f2fd")]),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
        ]))
        elements.append(t)

    return elements


def _format_mcq_content(text, styles, is_arabic):
    elements = []
    questions = _parse_mcq_text(text)

    if not questions:
        for line in text.split("\n"):
            if line.strip():
                elements.append(Paragraph(_process_line(line.strip(), is_arabic), styles["body"]))
        return elements

    for i, q in enumerate(questions, 1):
        q_text = _process_line(q["question"], is_arabic)
        elements.append(Paragraph(f"<b>Q{i}.</b> {q_text}", styles["question"]))
        for opt in q["options"]:
            opt_text = _process_line(opt, is_arabic)
            elements.append(Paragraph(opt_text, styles["option"]))
        if q["answer"]:
            ans_text = _process_line(q["answer"], is_arabic)
            elements.append(Paragraph(f"<b>Answer:</b> {ans_text}", styles["answer"]))
        elements.append(Spacer(1, 4))
        elements.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#e0e0e0"), spaceAfter=4))

    return elements


def generate_pdf(content, output_path, title, is_arabic=True, is_mcq=False):
    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        rightMargin=50,
        leftMargin=50,
        topMargin=50,
        bottomMargin=50,
    )

    styles = _get_styles(is_arabic)
    elements = []

    processed_title = _process_line(title, is_arabic) if is_arabic else title
    elements.append(Paragraph(processed_title, styles["title"]))
    elements.append(HRFlowable(width="60%", thickness=2, color=colors.HexColor("#1565c0"), spaceAfter=4))
    elements.append(Spacer(1, 16))

    if is_mcq:
        elements.extend(_format_mcq_content(content, styles, is_arabic))
    else:
        elements.extend(_format_summary_content(content, styles, is_arabic))

    doc.build(elements)
    return output_path
