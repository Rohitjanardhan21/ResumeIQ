"""
Resume PDF renderer.

One shared page structure (the single-column resume recruiters actually read)
with four visual treatments. Content is cleaned in resume_content first, so a
location string cannot land on the degree line and a cut-off clause cannot
land on the company line.
"""
import logging
import os
from dataclasses import dataclass

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)

from app.core.config import settings
from app.ml.resume_content import PreparedResume, prepare
from app.schemas.resume import OptimizedResume

logger = logging.getLogger(__name__)

PAGE = letter
PW, PH = PAGE

TEMPLATES = ["jake", "harvard", "awesomecv", "jsonresume"]
TEMPLATE_ALIASES = {
    "modern": "jake",
    "executive": "harvard",
    "minimal": "jsonresume",
    "creative": "awesomecv",
}

_FONTS_READY = False
SERIF = "Times-Roman"
SERIF_B = "Times-Bold"
SERIF_I = "Times-Italic"
SANS = "Helvetica"
SANS_B = "Helvetica-Bold"
SANS_I = "Helvetica-Oblique"


def _register_fonts() -> None:
    global _FONTS_READY, SERIF, SERIF_B, SERIF_I, SANS, SANS_B, SANS_I
    if _FONTS_READY:
        return
    windir = os.environ.get("WINDIR", r"C:\Windows")
    folder = os.path.join(windir, "Fonts")

    def reg(name: str, filename: str) -> bool:
        path = os.path.join(folder, filename)
        if not os.path.exists(path):
            return False
        pdfmetrics.registerFont(TTFont(name, path))
        return True

    if reg("Georgia", "georgia.ttf") and reg("Georgia-Bold", "georgiab.ttf") and reg("Georgia-Italic", "georgiai.ttf"):
        SERIF, SERIF_B, SERIF_I = "Georgia", "Georgia-Bold", "Georgia-Italic"
    if reg("Calibri", "calibri.ttf") and reg("Calibri-Bold", "calibrib.ttf") and reg("Calibri-Italic", "calibrii.ttf"):
        SANS, SANS_B, SANS_I = "Calibri", "Calibri-Bold", "Calibri-Italic"
    _FONTS_READY = True


@dataclass(frozen=True)
class Theme:
    font: str
    font_b: str
    font_i: str
    accent: str
    rule: str
    ink: str
    muted: str
    name_size: float
    name_align: int
    band: bool
    margin: float


THEMES = {
    "jake": Theme("serif", "serif", "serif", "#111111", "#111111", "#1a1a1a", "#444444", 18, TA_CENTER, False, 0.55),
    "harvard": Theme("serif", "serif", "serif", "#111111", "#222222", "#1a1a1a", "#333333", 16, TA_CENTER, False, 0.7),
    "awesomecv": Theme("sans", "sans", "sans", "#0E5480", "#0E5480", "#1c1c1c", "#4a4a4a", 20, TA_LEFT, True, 0.6),
    "jsonresume": Theme("sans", "sans", "sans", "#0F6E56", "#0F6E56", "#1a1a1a", "#555555", 20, TA_LEFT, False, 0.6),
}


def _face(theme: Theme, kind: str) -> str:
    table = {
        ("serif", "r"): SERIF, ("serif", "b"): SERIF_B, ("serif", "i"): SERIF_I,
        ("sans", "r"): SANS, ("sans", "b"): SANS_B, ("sans", "i"): SANS_I,
    }
    return table[(theme.font, kind)]


def _esc(text: str) -> str:
    return (text or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def generate_pdf(resume: OptimizedResume, session_id: str, template: str = "jake") -> str:
    _register_fonts()
    template = TEMPLATE_ALIASES.get(template, template)
    template = template if template in TEMPLATES else "jake"
    out = os.path.join(settings.output_dir, f"{session_id}_{template}.pdf")
    _render(prepare(resume), out, THEMES[template])
    logger.info("PDF [%s] → %s", template, out)
    return out


def generate_docx(resume: OptimizedResume, session_id: str, template: str = "jake") -> str:
    from app.ml.docx_generator import build_docx
    out = os.path.join(settings.output_dir, f"{session_id}_resume.docx")
    build_docx(resume, out)
    return out


class _Band(object):
    """Full-width coloured header. Drawn as a flowable so the name sits in the band."""

    def __init__(self, prepared: PreparedResume, theme: Theme, content_width: float, margin: float):
        from reportlab.platypus import Flowable
        self._Flowable = Flowable
        self.prepared = prepared
        self.theme = theme
        self.content_width = content_width
        self.margin = margin
        self.height = 68

    def make(self):
        parent = self

        class Band(self._Flowable):
            def wrap(self, aw, ah):
                return (aw, parent.height)

            def draw(self):
                c = self.canv
                c.saveState()
                c.setFillColor(colors.HexColor(parent.theme.accent))
                c.rect(-parent.margin, -6, PW, parent.height + 12, fill=1, stroke=0)
                c.setFillColor(colors.white)
                c.setFont(_face(parent.theme, "b"), parent.theme.name_size)
                c.drawString(0, 34, parent.prepared.name)
                c.setFont(_face(parent.theme, "r"), 8.5)
                y = 46
                for bit in parent.prepared.contact_bits[:5]:
                    c.drawRightString(parent.content_width, y, bit)
                    y -= 11
                c.restoreState()

        return Band()


def _render(doc_data: PreparedResume, path: str, theme: Theme) -> None:
    margin = theme.margin * inch
    width = PW - 2 * margin
    ink = colors.HexColor(theme.ink)
    muted = colors.HexColor(theme.muted)
    accent = colors.HexColor(theme.accent)
    rule = colors.HexColor(theme.rule)
    body = _face(theme, "r")
    bold = _face(theme, "b")
    italic = _face(theme, "i")

    def S(name, **kw):
        return ParagraphStyle(name, **kw)

    name_s = S("name", fontName=bold, fontSize=theme.name_size, leading=theme.name_size + 2,
               textColor=ink, alignment=theme.name_align, spaceAfter=1)
    contact_s = S("contact", fontName=body, fontSize=9, leading=12,
                  textColor=muted, alignment=theme.name_align, spaceAfter=2)
    sec_s = S("sec", fontName=bold, fontSize=10.5, leading=13,
              textColor=accent, spaceBefore=0, spaceAfter=0, tracking=0.6)
    left_s = S("left", fontName=bold, fontSize=10.5, leading=13, textColor=ink)
    right_s = S("right", fontName=body, fontSize=9.5, leading=12, textColor=muted, alignment=TA_RIGHT)
    meta_s = S("meta", fontName=italic, fontSize=10, leading=12, textColor=muted, spaceBefore=0, spaceAfter=1)
    bullet_s = S("bullet", fontName=body, fontSize=10, leading=12.8, textColor=ink,
                 leftIndent=12, bulletIndent=1, bulletFontName=body, bulletFontSize=9, spaceBefore=0.4, spaceAfter=0.4)
    skill_s = S("skill", fontName=body, fontSize=10, leading=13.2, textColor=ink, spaceBefore=0.6, spaceAfter=0.4)

    top = (0.85 * inch) if theme.band else (0.5 * inch)
    doc = SimpleDocTemplate(
        path, pagesize=PAGE,
        leftMargin=margin, rightMargin=margin,
        topMargin=top, bottomMargin=0.5 * inch,
        title=doc_data.name,
        author=doc_data.name,
    )

    story = []
    if theme.band:
        story.append(_Band(doc_data, theme, width, margin).make())
        story.append(Spacer(1, 8))
    else:
        story.append(Paragraph(_esc(doc_data.name), name_s))
        if doc_data.contact:
            story.append(Paragraph(_esc(doc_data.contact), contact_s))
        story.append(HRFlowable(width="100%", thickness=1, color=rule, spaceBefore=2, spaceAfter=2))

    def section(title: str):
        block = [
            Spacer(1, 7),
            Paragraph(title.upper(), sec_s),
            HRFlowable(width="100%", thickness=0.6, color=rule, spaceBefore=1, spaceAfter=3),
        ]
        return block

    def row(left: str, right: str):
        left_w = width * 0.72
        right_w = width * 0.28
        table = Table(
            [[Paragraph(_esc(left), left_s), Paragraph(_esc(right), right_s)]],
            colWidths=[left_w, right_w],
        )
        table.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 1),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ]))
        return table

    def bullets(items: list[str]):
        return [Paragraph(_esc(item), bullet_s, bulletText="•") for item in items]

    if doc_data.education:
        block = section("Education")
        for edu in doc_data.education:
            block.append(row(edu.school, edu.dates))
            if edu.detail:
                block.append(Paragraph(_esc(edu.detail), meta_s))
        story.append(KeepTogether(block))

    if doc_data.experience:
        story.extend(section("Experience"))
        for job in doc_data.experience:
            block = [row(job.title, job.dates)]
            if job.meta:
                block.append(Paragraph(_esc(job.meta), meta_s))
            block.extend(bullets(job.bullets))
            block.append(Spacer(1, 3))
            story.append(KeepTogether(block))

    if doc_data.projects:
        story.extend(section("Projects"))
        for proj in doc_data.projects:
            block = [Paragraph(f"<b>{_esc(proj.title)}</b>", left_s), Spacer(1, 1)]
            block.extend(bullets(proj.bullets))
            block.append(Spacer(1, 3))
            story.append(KeepTogether(block))

    if doc_data.skill_rows or doc_data.certifications:
        block = section("Skills")
        for label, value in doc_data.skill_rows:
            block.append(Paragraph(f"<b>{_esc(label)}:</b>  {_esc(value)}", skill_s))
        if doc_data.certifications:
            block.append(Paragraph(f"<b>Certifications:</b>  {_esc(doc_data.certifications)}", skill_s))
        story.append(KeepTogether(block))

    doc.build(story)
