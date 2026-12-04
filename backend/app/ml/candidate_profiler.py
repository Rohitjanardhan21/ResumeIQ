"""
Candidate Profiler
Builds a CandidateProfile from raw resume text.
"""
import logging
import re
from typing import Optional

import spacy

from app.ml.resume_parser import (
    split_into_sections,
    extract_contact_info,
    extract_skills_from_text,
    extract_bullets,
    parse_date_range,
    DATE_RE,
    _BULLET_CHARS,
    _match_section_header,
)
from app.schemas.resume import (
    CandidateProfile, ContactInfo,
    WorkExperience, Education, Project, Certification,
)

logger = logging.getLogger(__name__)

try:
    nlp = spacy.load("en_core_web_sm")
except OSError:
    logger.warning("spaCy model not found.")
    nlp = None


def build_candidate_profile(raw_text: str) -> CandidateProfile:
    sections = split_into_sections(raw_text)

    contact_text = sections.get("header", "") + "\n" + sections.get("contact", "")
    contact = ContactInfo(**extract_contact_info(contact_text))

    skills = extract_skills_from_text(sections.get("skills", ""))
    if not skills and nlp:
        skills = _extract_skills_via_nlp(raw_text)

    return CandidateProfile(
        contact=contact,
        summary=_clean_summary(sections.get("summary", "")),
        skills=skills,
        experience=_parse_experience(sections.get("experience", "")),
        education=_parse_education(sections.get("education", "")),
        projects=_parse_projects(sections.get("projects", "")),
        certifications=_parse_certifications(sections.get("certifications", "")),
        achievements=extract_bullets(sections.get("achievements", "")),
        languages=_parse_languages(sections.get("languages", "")),
    )


def _clean_summary(text: str) -> Optional[str]:
    text = text.strip()
    if not text:
        return None
    # Remove bullet prefixes if the summary was incorrectly bulleted
    text = re.sub(r"^[•●►▸\-–*›\s]+", "", text)
    return text or None


# ─── Experience ───────────────────────────────────────────────────────────────

# A job header line pattern:
#   "Intel Corporation  |  Software Engineer"
#   "Software Engineer — Intel Corporation"
#   "Software Engineer at Intel    May 2023 – Present"
# Key: contains a company/title separator OR is followed by a date line
_JOB_SEP_RE = re.compile(
    r"\s+(?:[|@–—]|(?<!\-)[-](?![-]))\s+|\s+at\s+",
    re.IGNORECASE,
)

# Lines that are definitely NOT job headers:
_BULLET_START_RE = re.compile(r"^[" + re.escape(_BULLET_CHARS) + r"]")


def _parse_experience(text: str) -> list[WorkExperience]:
    if not text.strip():
        return []

    lines = [l.strip() for l in text.split("\n") if l.strip()]
    jobs: list[dict] = []
    cur: Optional[dict] = None
    pending_company: Optional[str] = None  # company name seen before the role line

    i = 0
    while i < len(lines):
        line = lines[i]

        if _match_section_header(line):
            i += 1
            continue

        is_bullet  = bool(_BULLET_START_RE.match(line))
        has_sep    = bool(_JOB_SEP_RE.search(line))
        has_date   = bool(DATE_RE.search(line))
        word_count = len(line.split())

        # Look ahead for date on next line
        next_is_date = (
            i + 1 < len(lines)
            and bool(DATE_RE.search(lines[i + 1]))
            and not _BULLET_START_RE.match(lines[i + 1])
        )

        # ── Case 1: Line with separator → job header ──────────────────────
        is_role_line = (
            not is_bullet
            and word_count <= 15
            and not has_date
            and has_sep
            and not DATE_RE.search(line)  # exclude "May 2024 - July 2024"
        )

        # ── Case 2: Short company-name line (no separator) followed by
        #    a location line or a role line ─────────────────────────────────
        # Pattern: "Intel Corporation\nBengaluru, India\nAI Intern — Sub-team\nDates"
        is_company_name = (
            not is_bullet
            and not has_sep
            and not has_date
            and word_count <= 5
            and _looks_like_company(line)
        )

        if is_role_line:
            if cur:
                jobs.append(cur)
            title, company = _split_title_company(line)
            # If we have a pending company from the previous standalone line, use it
            if pending_company:
                company = pending_company
                # DON'T clear pending_company — the next role may be at the same company
            cur = {
                "title":       title,
                "company":     company,
                "start_date":  None,
                "end_date":    None,
                "is_current":  False,
                "raw_bullets": [],
                "date_line":   "",
                "location":    None,
            }

        elif is_company_name and not cur:
            # Store for the next role line — but skip location lines
            if not _looks_like_location(line):
                pending_company = line

        elif is_company_name and cur:
            # A new company name appeared while we're in a job block
            # — means the next job is at a different company
            if not _looks_like_location(line):
                jobs.append(cur)
                cur = None
                pending_company = line

        elif cur is not None:
            if has_date and not is_bullet and word_count <= 8 and not cur["date_line"]:
                start, end, is_cur = parse_date_range(line)
                cur["start_date"] = start
                cur["end_date"]   = end
                cur["is_current"] = is_cur
                cur["date_line"]  = line
            elif not has_date and not is_bullet and word_count <= 6 and _looks_like_location(line):
                if not cur["location"]:
                    cur["location"] = line
            else:
                cur["raw_bullets"].append(line)

        elif next_is_date and not is_bullet and word_count <= 12 and not has_date:
            # Fallback: treat this as a job header even without a separator
            if cur:
                jobs.append(cur)
            cur = {
                "title":       line,
                "company":     pending_company or line,
                "start_date":  None,
                "end_date":    None,
                "is_current":  False,
                "raw_bullets": [],
                "date_line":   "",
                "location":    None,
            }
            pending_company = None

        i += 1

    if cur:
        jobs.append(cur)

    results = []
    for job in jobs:
        bullets = extract_bullets("\n".join(job["raw_bullets"]))
        bullets = [
            b for b in bullets
            if not (DATE_RE.search(b) and len(b.split()) <= 6)
        ]
        techs = _extract_tech_mentions(" ".join(bullets))
        results.append(WorkExperience(
            company=job["company"] or "Unknown",
            title=job["title"]     or "Unknown",
            start_date=job["start_date"],
            end_date=job["end_date"],
            is_current=job["is_current"],
            location=job.get("location"),
            bullets=bullets,
            technologies=techs,
        ))

    return _merge_orphan_entries(results)


def _merge_orphan_entries(jobs: list[WorkExperience]) -> list[WorkExperience]:
    """
    Merge header-only entries (title == company, no bullets) with the
    following real role entry. Handles resumes where the company name
    appears on its own line before the job title.

    Example:
      {"company": "Intel Corporation", "title": "Intel Corporation", bullets: []}
      {"company": "Edge Deployment",   "title": "AIML Intern",       bullets: [...]}
    becomes:
      {"company": "Intel Corporation", "title": "AIML Intern",       bullets: [...]}
    """
    merged: list[WorkExperience] = []
    i = 0
    while i < len(jobs):
        job = jobs[i]
        is_orphan = (not job.bullets and job.title == job.company)
        if is_orphan and i + 1 < len(jobs):
            nxt = jobs[i + 1]
            merged.append(WorkExperience(
                company=job.company,
                title=nxt.title,
                start_date=job.start_date or nxt.start_date,
                end_date=job.end_date or nxt.end_date,
                is_current=job.is_current or nxt.is_current,
                bullets=nxt.bullets,
                technologies=nxt.technologies,
                location=nxt.location,
            ))
            i += 2
        else:
            merged.append(job)
            i += 1
    return merged


def _split_title_company(line: str) -> tuple[str, str]:
    """
    Split a job header line into (title, company).
    """
    for sep in [" | ", " — ", " – ", " - ", " @ "]:
        if sep in line:
            parts = line.split(sep, 1)
            left, right = parts[0].strip(), parts[1].strip()
            if _looks_like_company(left) and not _looks_like_company(right):
                return right, left
            return left, right
    m = re.match(r"^(.+?)\s+at\s+(.+)$", line, re.IGNORECASE)
    if m:
        return m.group(1).strip(), m.group(2).strip()
    m = re.match(r"^(.+?)\s{2,}(.+)$", line)
    if m:
        return m.group(1).strip(), m.group(2).strip()
    return line.strip(), line.strip()


_COMPANY_SUFFIXES_RE = re.compile(
    r"\b(Corporation|Corp|Inc|Ltd|LLC|Company|Co\b|Group|Technologies|Systems"
    r"|Solutions|Services|Labs?|Studio|University|Institute|School)\b",
    re.IGNORECASE,
)
_ROLE_WORDS = {
    "engineer", "developer", "analyst", "manager", "intern", "lead",
    "senior", "junior", "staff", "director", "officer", "head", "architect",
    "scientist", "researcher", "consultant", "associate",
}
# Location patterns — "City, State" or "City, Country" — NOT company names
_LOCATION_RE = re.compile(
    r"^[A-Z][a-zA-Z\s]+,\s+[A-Z][a-zA-Z\s]+$"
)


def _looks_like_company(text: str) -> bool:
    # Locations like "Bengaluru, India" match the capitalised pattern but are NOT companies
    if _LOCATION_RE.match(text.strip()):
        return False
    if _COMPANY_SUFFIXES_RE.search(text):
        return True
    words = text.split()
    if len(words) <= 5 and all(w[0].isupper() for w in words if w):
        if not any(w.lower() in _ROLE_WORDS for w in words):
            return True
    return False


def _looks_like_location(text: str) -> bool:
    return bool(_LOCATION_RE.match(text.strip()))

def _parse_education(text: str) -> list[Education]:
    if not text.strip():
        return []

    # Split on blank lines first
    entries = re.split(r"\n{2,}", text.strip())
    if len(entries) == 1:
        entries = [text.strip()]

    results = []
    for entry in entries:
        lines = [l.strip() for l in entry.split("\n") if l.strip()]
        if not lines:
            continue

        institution = lines[0]

        # Find degree — first non-date, non-location, non-GPA line after institution
        degree = None
        field = None
        location = None
        for line in lines[1:]:
            if DATE_RE.search(line) and len(line.split()) <= 8:
                continue
            if re.match(r"^\d+\.\d+", line):   # GPA
                continue
            if re.match(r"^(gpa|cgpa)", line, re.IGNORECASE):
                continue
            if _BULLET_START_RE.match(line):
                continue
            if _looks_like_location(line):
                location = line
                continue
            if line[0].islower():
                continue
            if not degree:
                degree = line
                field_m = re.search(r"\bin\s+(.+)$", line, re.IGNORECASE)
                if field_m:
                    field = field_m.group(1).strip()
                break

        # Find date anywhere in entry
        date_line = next((l for l in lines if DATE_RE.search(l)), "")
        start, end, _ = parse_date_range(date_line)

        gpa_m = re.search(r"(?:GPA|CGPA)[:\s]+(\d+\.?\d*)", entry, re.IGNORECASE)
        gpa = gpa_m.group(1) if gpa_m else None

        results.append(Education(
            institution=institution,
            degree=degree,
            field_of_study=field,
            location=location,
            start_date=start,
            end_date=end,
            gpa=gpa,
        ))

    return results


# ─── Projects ─────────────────────────────────────────────────────────────────

# A project name line is:
# - Short-to-medium (≤ 15 words)
# - Starts with a capital letter
# - NOT a bullet
# - Often contains | or — separating name from tech stack
_PROJECT_HDR_RE = re.compile(
    r"^[A-Z][^•\n]{3,80}$"
)
_PROJECT_TECH_SEP_RE = re.compile(r"\s*[|—–]\s*")


def _parse_projects(text: str) -> list[Project]:
    if not text.strip():
        return []

    lines = [l.strip() for l in text.split("\n") if l.strip()]
    projects: list[Project] = []
    cur_name: Optional[str]   = None
    cur_desc: Optional[str]   = None
    cur_techs: list[str]      = []
    cur_bullets_raw: list[str] = []

    def _flush():
        if cur_name:
            projects.append(Project(
                name=cur_name,
                description=cur_desc,
                technologies=cur_techs[:],
                bullets=extract_bullets("\n".join(cur_bullets_raw)),
            ))

    for line in lines:
        is_bullet = bool(_BULLET_START_RE.match(line))
        clean     = line.lstrip(_BULLET_CHARS + " ").strip()
        word_cnt  = len(clean.split())

        # Detect project header:
        # Not a bullet, starts uppercase, ≤ 15 words, ideally has | or —
        is_proj_hdr = (
            not is_bullet
            and word_cnt <= 15
            and clean and clean[0].isupper()
            and not _match_section_header(clean)
            and not DATE_RE.search(clean)
            and (
                "|" in clean or "—" in clean or "–" in clean
                or re.search(
                    r"\b(System|Assistant|Engine|Platform|Tool|Net|Bot|App|Dashboard"
                    r"|Framework|Pipeline|Model|Detector|Analyzer|Generator)\b",
                    clean
                )
            )
        )

        if is_proj_hdr:
            _flush()
            cur_bullets_raw = []

            # Parse "Project Name | Tech1, Tech2" or "Project Name — description"
            if "|" in clean:
                parts = clean.split("|", 1)
                cur_name  = parts[0].strip().strip("–—")
                tech_part = parts[1].strip()
                cur_techs = [t.strip() for t in re.split(r"[,|]", tech_part) if t.strip() and len(t.strip()) < 30]
            else:
                cur_name  = clean
                cur_techs = _extract_tech_mentions(clean)

            cur_desc = None

        elif cur_name and is_bullet:
            cur_bullets_raw.append(line)

        elif cur_name and not is_bullet and not cur_desc:
            # A lowercase line is a wrapped bullet, not a project tagline.
            if clean and clean[0].islower():
                if cur_bullets_raw:
                    cur_bullets_raw[-1] = cur_bullets_raw[-1].rstrip() + " " + clean
                else:
                    cur_bullets_raw.append(clean)
            elif word_cnt > 3 and clean[0].isupper():
                cur_desc = clean
            else:
                cur_bullets_raw.append(line)

        elif cur_name:
            cur_bullets_raw.append(line)

    _flush()
    return projects


# ─── Certifications ───────────────────────────────────────────────────────────

def _parse_certifications(text: str) -> list[Certification]:
    if not text.strip():
        return []

    results: list[Certification] = []

    # First normalise — split on "  |  " (double-space pipe) used in some resumes
    # and newlines
    text = re.sub(r"\s*\|\s*", "\n", text)
    text = re.sub(r"[•●►▸›]+", "\n", text)

    for line in text.split("\n"):
        line = line.strip().strip("-–|•›* ")
        if not line or len(line) < 4:
            continue

        # Extract year
        year_m = re.search(r"\b(20\d{2}|19\d{2})\b", line)
        date   = year_m.group() if year_m else None

        # Extract issuer — after "—", "–", "by", "from", or ","
        issuer_m = re.search(
            r"(?:—|–|-|,|by|from|issued\s+by)\s*([A-Z][A-Za-z\s&]+?)(?:\s*\(|\s*$|\s*\|)",
            line, re.IGNORECASE
        )
        issuer = issuer_m.group(1).strip() if issuer_m else None

        # Clean name
        name = line
        if date:
            name = name.replace(date, "").strip(" ,-–")
        if issuer and issuer_m:
            name = name[:issuer_m.start()].strip(" ,—–|-")

        name = name.strip(" ,—–|-|•›")
        if name and len(name) > 3:
            results.append(Certification(name=name, issuer=issuer, date=date))

    # Deduplicate by name
    seen = set()
    deduped = []
    for cert in results:
        key = cert.name.lower().strip()
        if key not in seen:
            seen.add(key)
            deduped.append(cert)

    return deduped


def _parse_languages(text: str) -> list[str]:
    if not text.strip():
        return []
    return [l.strip() for l in re.split(r"[,\n•]+", text) if l.strip()]


# ─── Utilities ────────────────────────────────────────────────────────────────

def _split_blank_entries(text: str) -> list[str]:
    chunks = re.split(r"\n{2,}", text)
    return [c.strip() for c in chunks if c.strip()] or [text]


TECH_KEYWORDS = {
    "python", "javascript", "typescript", "java", "c++", "c#", "go", "rust",
    "react", "angular", "vue", "node.js", "fastapi", "django", "flask",
    "docker", "kubernetes", "aws", "azure", "gcp", "git", "postgresql",
    "mysql", "mongodb", "redis", "kafka", "spark", "tensorflow", "pytorch",
    "scikit-learn", "sklearn", "pandas", "numpy", "sql", "html", "css",
    "linux", "ansible", "terraform", "jenkins", "bash", "onnx", "opencv",
    "mlops", "rag", "llm", "faiss", "grafana", "prometheus", "power bi",
    "tableau", "excel", "flask", "rest", "graphql",
}


def _extract_tech_mentions(text: str) -> list[str]:
    found = []
    lower = text.lower()
    for tech in TECH_KEYWORDS:
        if re.search(r"\b" + re.escape(tech) + r"\b", lower):
            found.append(tech)
    return found


def _extract_skills_via_nlp(text: str) -> list[str]:
    if not nlp:
        return []
    doc = nlp(text[:5000])
    skills = set()
    for ent in doc.ents:
        if ent.label_ in ("ORG", "PRODUCT", "WORK_OF_ART"):
            if 1 < len(ent.text) < 40:
                skills.add(ent.text.strip())
    return list(skills)
