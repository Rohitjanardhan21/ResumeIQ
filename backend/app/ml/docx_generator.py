"""DOCX resume in the same single-column structure as the PDF."""
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

from app.ml.resume_content import prepare
from app.schemas.resume import OptimizedResume

INK = RGBColor(0x1A, 0x1A, 0x1A)
MUTED = RGBColor(0x44, 0x44, 0x44)


def _rule(paragraph, color="1A1A1A", size="8"):
    p_pr = paragraph._p.get_or_add_pPr()
    borders = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), size)
    bottom.set(qn("w:space"), "1")
    bottom.set(qn("w:color"), color)
    borders.append(bottom)
    p_pr.append(borders)


def _run(paragraph, text, *, size=10.5, bold=False, italic=False, color=INK):
    run = paragraph.add_run(text)
    run.bold = bold
    run.italic = italic
    run.font.size = Pt(size)
    run.font.color.rgb = color
    run.font.name = "Georgia"
    return run


def build_docx(resume: OptimizedResume, path: str):
    data = prepare(resume)
    doc = Document()
    section = doc.sections[0]
    section.top_margin = Inches(0.55)
    section.bottom_margin = Inches(0.5)
    section.left_margin = Inches(0.65)
    section.right_margin = Inches(0.65)
    usable = section.page_width - section.left_margin - section.right_margin

    normal = doc.styles["Normal"]
    normal.font.name = "Georgia"
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = INK

    name = doc.add_paragraph()
    name.alignment = WD_ALIGN_PARAGRAPH.CENTER
    name.paragraph_format.space_after = Pt(1)
    _run(name, data.name, size=18, bold=True)

    if data.contact:
        contact = doc.add_paragraph()
        contact.alignment = WD_ALIGN_PARAGRAPH.CENTER
        contact.paragraph_format.space_before = Pt(0)
        contact.paragraph_format.space_after = Pt(2)
        _run(contact, data.contact, size=9, color=MUTED)
        _rule(contact)

    def heading(text: str):
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(10)
        p.paragraph_format.space_after = Pt(2)
        _run(p, text.upper(), size=11, bold=True)
        _rule(p, size="6")

    def entry(left: str, right: str):
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.tab_stops.add_tab_stop(usable, WD_TAB_ALIGNMENT.RIGHT)
        _run(p, left, size=11, bold=True)
        if right:
            _run(p, "\t" + right, size=10, color=MUTED)

    def meta(text: str):
        if not text:
            return
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(1)
        _run(p, text, size=10, italic=True, color=MUTED)

    def bullet(text: str):
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Inches(0.2)
        p.paragraph_format.first_line_indent = Inches(-0.15)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(1)
        _run(p, "•  " + text, size=10.5)

    if data.education:
        heading("Education")
        for edu in data.education:
            entry(edu.school, edu.dates)
            meta(edu.detail)

    if data.experience:
        heading("Experience")
        for job in data.experience:
            entry(job.title, job.dates)
            meta(job.meta)
            for item in job.bullets:
                bullet(item)

    if data.projects:
        heading("Projects")
        for proj in data.projects:
            entry(proj.title, "")
            for item in proj.bullets:
                bullet(item)

    if data.skill_rows or data.certifications:
        heading("Skills")
        for label, value in data.skill_rows:
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(1)
            p.paragraph_format.space_after = Pt(1)
            _run(p, f"{label}:  ", size=10.5, bold=True)
            _run(p, value, size=10.5)
        if data.certifications:
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(1)
            _run(p, "Certifications:  ", size=10.5, bold=True)
            _run(p, data.certifications, size=10.5)

    doc.save(path)
