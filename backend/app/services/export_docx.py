"""Word export of the case brief (synopsis + list of dates), formatted for court use."""

import io
from datetime import date
from typing import Any

from docx import Document as DocxDocument
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt

from app.models import Case


def display_date(value: str) -> str:
    """Indian court convention: DD.MM.YYYY."""
    try:
        return date.fromisoformat(value).strftime("%d.%m.%Y")
    except (ValueError, TypeError):
        return value


def build_brief_docx(case: Case, brief: dict[str, Any]) -> bytes:
    doc = DocxDocument()
    style = doc.styles["Normal"]
    style.font.name = "Times New Roman"
    style.font.size = Pt(12)

    heading = doc.add_paragraph()
    heading.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = heading.add_run(case.title.upper())
    run.bold = True
    run.font.size = Pt(14)
    details = " | ".join(x for x in (case.court, case.case_number) if x)
    if details:
        doc.add_paragraph(details).alignment = WD_ALIGN_PARAGRAPH.CENTER

    doc.add_heading("SYNOPSIS", level=1)
    for para in brief.get("synopsis", "").split("\n\n"):
        if para.strip():
            p = doc.add_paragraph(para.strip())
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    doc.add_heading("LIST OF DATES AND EVENTS", level=1)
    table = doc.add_table(rows=1, cols=2)
    table.style = "Table Grid"
    header = table.rows[0].cells
    header[0].text, header[1].text = "DATE", "PARTICULARS"
    for cell in header:
        cell.paragraphs[0].runs[0].bold = True
    for item in brief.get("list_of_dates", []):
        row = table.add_row().cells
        row[0].text = display_date(item.get("date", ""))
        row[1].text = item.get("event", "")

    if brief.get("issues"):
        doc.add_heading("POINTS FOR CONSIDERATION", level=1)
        for issue in brief["issues"]:
            doc.add_paragraph(issue, style="List Number")

    note = doc.add_paragraph()
    note_run = note.add_run(
        "Prepared with ALIA (AI assistant). Verify all facts, dates and references against the record before filing."
    )
    note_run.italic = True
    note_run.font.size = Pt(9)

    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()
