"""
Generates downloadable files (txt / docx / pdf) from summary or chat content.
"""
import os
import uuid
import re

from docx import Document as DocxDocument
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.units import inch

from config import EXPORT_DIR


def _clean_line(line: str) -> str:
    return re.sub(r"^[\*\-\u2022]\s*", "", line).replace("**", "").strip()


def export_txt(title: str, content: str) -> str:
    file_id = uuid.uuid4().hex[:8]
    path = os.path.join(EXPORT_DIR, f"{title[:40]}_{file_id}.txt")
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"{title}\n{'=' * len(title)}\n\n{content}")
    return path


def export_docx(title: str, content: str) -> str:
    file_id = uuid.uuid4().hex[:8]
    path = os.path.join(EXPORT_DIR, f"{title[:40]}_{file_id}.docx")
    doc = DocxDocument()
    doc.add_heading(title, level=1)
    for raw_line in content.split("\n"):
        line = raw_line.strip()
        if not line:
            doc.add_paragraph("")
            continue
        if line.startswith("**") and line.endswith("**"):
            doc.add_heading(line.strip("*"), level=2)
        elif line.startswith(("- ", "* ", "\u2022 ")):
            doc.add_paragraph(_clean_line(line), style="List Bullet")
        else:
            doc.add_paragraph(line)
    doc.save(path)
    return path


def export_pdf(title: str, content: str) -> str:
    file_id = uuid.uuid4().hex[:8]
    path = os.path.join(EXPORT_DIR, f"{title[:40]}_{file_id}.pdf")
    doc = SimpleDocTemplate(path, pagesize=LETTER,
                             leftMargin=0.9 * inch, rightMargin=0.9 * inch,
                             topMargin=0.9 * inch, bottomMargin=0.9 * inch)
    styles = getSampleStyleSheet()
    story = [Paragraph(title, styles["Title"]), Spacer(1, 16)]
    for raw_line in content.split("\n"):
        line = raw_line.strip()
        if not line:
            story.append(Spacer(1, 8))
            continue
        safe_line = line.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        if line.startswith("**") and line.endswith("**"):
            story.append(Paragraph(f"<b>{safe_line.strip('*')}</b>", styles["Heading2"]))
        elif line.startswith(("- ", "* ", "\u2022 ")):
            story.append(Paragraph(f"&bull; {_clean_line(safe_line)}", styles["Normal"]))
        else:
            story.append(Paragraph(safe_line, styles["Normal"]))
    doc.build(story)
    return path


def export_content(title: str, content: str, fmt: str) -> str:
    fmt = fmt.lower()
    if fmt == "txt":
        return export_txt(title, content)
    if fmt == "docx":
        return export_docx(title, content)
    if fmt == "pdf":
        return export_pdf(title, content)
    raise ValueError(f"Unsupported export format: {fmt}")
