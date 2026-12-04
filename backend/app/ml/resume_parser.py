"""
Resume Parser — robust extraction from PDF and DOCX.

Key design decisions:
- PDF text extracted block-by-block (preserves layout better than raw text stream)
- Section detection requires lines to be SHORT (≤ 6 words) to avoid false positives
  on lines like "In" which is not a section header
- Date regex captures full "Month YYYY" and "Month YYYY – Month YYYY" patterns
- Bullet merger joins continuation lines (lowercase start, or connector words)
- Skills parser preserves category groupings rather than splitting on every delimiter
"""
import re
import logging
from io import BytesIO
from typing import Optional

logger = logging.getLogger(__name__)


# ─── Text Extraction ─────────────────────────────────────────────────────────

def extract_text_from_pdf(file_path: str | None = None, content: bytes | None = None) -> str:
    import fitz  # PyMuPDF
    text_parts = []
    if content is not None:
        document = fitz.open(stream=content, filetype="pdf")
    elif file_path is not None:
        document = fitz.open(file_path)
    else:
        raise ValueError("A file path or file content is required")
    with document as doc:
        for page in doc:
            # Sort blocks top→bottom, left→right for correct reading order
            blocks = page.get_text("blocks")
            blocks.sort(key=lambda b: (round(b[1] / 10) * 10, b[0]))
            for block in blocks:
                txt = block[4].strip()
                if txt:
                    text_parts.append(txt)
    return "\n".join(text_parts)


def extract_text_from_docx(file_path: str | None = None, content: bytes | None = None) -> str:
    from docx import Document
    if content is not None:
        doc = Document(BytesIO(content))
    elif file_path is not None:
        doc = Document(file_path)
    else:
        raise ValueError("A file path or file content is required")
    paras = [p.text for p in doc.paragraphs if p.text.strip()]
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                if cell.text.strip():
                    paras.append(cell.text.strip())
    return "\n".join(paras)


def extract_raw_text(
    file_path: str | None,
    file_type: str,
    content: bytes | None = None,
) -> str:
    ext = f".{file_type.lstrip('.').lower()}"
    if ext == ".pdf":
        return extract_text_from_pdf(file_path, content)
    elif ext == ".docx":
        return extract_text_from_docx(file_path, content)
    raise ValueError(f"Unsupported file type: {ext}")


# ─── Section Headers ─────────────────────────────────────────────────────────

SECTION_HEADERS: dict[str, list[str]] = {
    "summary":        ["summary", "objective", "profile", "about", "about me",
                       "professional summary", "career objective", "career summary",
                       "professional profile"],
    "skills":         ["skills", "technical skills", "core competencies",
                       "technologies", "tools", "tech stack", "key skills",
                       "technical expertise", "areas of expertise"],
    "experience":     ["experience", "work experience", "employment",
                       "professional experience", "work history", "career history",
                       "employment history", "internship", "internships"],
    "education":      ["education", "academic background", "qualifications",
                       "academic qualifications", "academic history"],
    "projects":       ["projects", "personal projects", "academic projects",
                       "portfolio", "key projects", "notable projects",
                       "selected projects"],
    "certifications": ["certifications", "certificates", "courses",
                       "licenses", "credentials", "professional certifications",
                       "achievements & certifications"],
    "achievements":   ["achievements", "awards", "honors", "accomplishments",
                       "recognition", "awards & honors", "honors & awards"],
    "languages":      ["languages", "spoken languages"],
}

# A section header must be ≤ 6 words AND not look like a bullet / sentence
_MAX_HDR_WORDS = 6


def split_into_sections(text: str) -> dict[str, str]:
    lines = text.split("\n")
    sections: dict[str, list[str]] = {"header": []}
    current = "header"

    for line in lines:
        clean = line.strip()
        if not clean:
            continue
        matched = _match_section_header(clean)
        if matched:
            current = matched
            sections.setdefault(current, [])
        else:
            sections.setdefault(current, []).append(clean)

    return {k: "\n".join(v) for k, v in sections.items()}


def _match_section_header(line: str) -> Optional[str]:
    # Must be short — real headings are never long sentences
    words = line.split()
    if len(words) > _MAX_HDR_WORDS:
        return None
    # Must not start with a bullet character
    if line[0] in "•●►▸-–*·›":
        return None
    # Must not contain digits (dates, percentages, etc.)
    if re.search(r"\d", line):
        return None

    lower = line.lower().strip(":-_ \t•›")
    for section, keywords in SECTION_HEADERS.items():
        if lower in keywords:
            return section
        for kw in keywords:
            if lower == kw:
                return section
    return None


# ─── Contact Extraction ───────────────────────────────────────────────────────

EMAIL_RE    = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")
PHONE_RE    = re.compile(r"(\+?\d[\d\s\-().]{7,15}\d)")
LINKEDIN_RE = re.compile(r"linkedin\.com/in/[\w\-]+", re.IGNORECASE)
GITHUB_RE   = re.compile(r"github\.com/[\w\-]+", re.IGNORECASE)
URL_RE      = re.compile(r"https?://[\w./?=#&\-/]+", re.IGNORECASE)

# Full date patterns — must have a 4-digit year to be unambiguous
DATE_RE = re.compile(
    r"(?:"
    # "January 2024" or "Jan 2024" or "Jan, 2024"
    r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?"
    r"|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
    r"[\s,.]+\d{4}"
    r"|"
    # "05/2024" or "2024-05"
    r"\d{1,2}[/\-]\d{4}"
    r"|"
    # "2020 – 2024" or "2020 - Present"
    r"\d{4}\s*[-–]\s*(?:\d{4}|[Pp]resent|[Cc]urrent|[Nn]ow)"
    r"|"
    # Standalone 4-digit year (lowest priority)
    r"\b\d{4}\b"
    r")",
    re.IGNORECASE,
)


def extract_contact_info(text: str) -> dict:
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    contact: dict = {}

    # Name: first short line that isn't an email/phone/url/bullet
    for line in lines[:8]:
        if (not EMAIL_RE.search(line)
                and not PHONE_RE.search(line)
                and not URL_RE.search(line)
                and not line.startswith(("•", "●", "›", "-", "http"))
                and 1 < len(line.split()) <= 6
                and not re.search(r"[|@]", line)):
            contact["name"] = line.strip()
            break

    for regex, key in [
        (EMAIL_RE, "email"), (PHONE_RE, "phone"),
        (LINKEDIN_RE, "linkedin"), (GITHUB_RE, "github"),
    ]:
        m = regex.search(text)
        if m:
            val = m.group().strip()
            if key in ("linkedin", "github") and not val.startswith("http"):
                val = "https://" + val
            contact[key] = val

    return contact


# ─── Skills Extraction ────────────────────────────────────────────────────────

def extract_skills_from_text(text: str) -> list[str]:
    """
    Parse a skills section into clean individual skill tokens.
    Handles both flat and category-grouped formats.
    """
    if not text.strip():
        return []

    # Remove everything inside parentheses — these are clarifications, not skill names
    # e.g. "Docker (Dockerfile authoring, image management)" → "Docker"
    text = re.sub(r"\([^)]*\)", "", text)

    # Remove category labels — text before a colon at start of a phrase
    # e.g. "Containers & Orchestration: Docker, Kubernetes" → "Docker, Kubernetes"
    text = re.sub(r"[A-Z][A-Za-z ,&/]+:\s*", " ", text)

    # Split on common delimiters
    raw = re.split(r"[,|•·\n\t›]+", text)
    skills = []
    for item in raw:
        item = item.strip().strip("●►▸-–*()")
        if not item:
            continue
        # Skip fragments — too long or contains filler words
        if len(item) > 40:
            continue
        words = item.split()
        if len(words) > 5:
            continue
        # Skip lines that are clearly category headers or fragments
        if re.search(r"\b(and|the|of|for|with|to|in|on|at|by)\b", item, re.IGNORECASE):
            if len(words) > 2:
                continue
        if 1 < len(item) <= 40:
            skills.append(item)

    return list(dict.fromkeys(skills))  # dedup preserving order


# ─── Bullet Extraction ────────────────────────────────────────────────────────

_BULLET_CHARS = "•●►▸-–*·›"
_CONTINUATION_RE = re.compile(
    r"^(?:"
    r"[a-z]"                        # starts lowercase
    r"|(?:and|or|to|with|for|of|at|by|in|the|a|an)\b"  # connector words
    r")",
)


def extract_bullets(text: str) -> list[str]:
    """
    Extract bullet-point lines, merging continuation lines and
    filtering out fragments under 6 words.
    """
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    bullets: list[str] = []
    pending = ""

    for line in lines:
        is_bullet = line[0] in _BULLET_CHARS if line else False
        clean = line.lstrip(_BULLET_CHARS + " ").strip()

        if not clean:
            if pending:
                bullets.append(pending)
                pending = ""
            continue

        # Is this line a continuation of the previous?
        is_continuation = bool(
            pending
            and not is_bullet
            and _CONTINUATION_RE.match(clean)
        )

        if is_continuation:
            # Merge — avoid double space
            pending = pending.rstrip() + " " + clean
        else:
            if pending:
                bullets.append(pending)
            pending = clean

    if pending:
        bullets.append(pending)

    # Filter: must be a proper sentence start (capital or digit) + at least 6 words
    result = []
    for b in bullets:
        b = b.strip()
        if len(b.split()) < 6:
            continue
        if not (b[0].isupper() or b[0].isdigit()):
            continue
        # Skip lines that are themselves section headers
        if _match_section_header(b):
            continue
        result.append(b)

    return result


# ─── Date Parsing ─────────────────────────────────────────────────────────────

def parse_date_range(text: str) -> tuple[Optional[str], Optional[str], bool]:
    """Return (start, end, is_current) from a date range string."""
    is_current = bool(re.search(
        r"\b(present|current|now|ongoing)\b", text, re.IGNORECASE
    ))
    dates = [m.strip() for m in DATE_RE.findall(text) if m.strip()]
    start = dates[0] if dates else None
    end   = dates[1] if len(dates) > 1 else ("Present" if is_current else None)
    return start, end, is_current
