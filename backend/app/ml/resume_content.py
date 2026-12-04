"""
Turn parsed resume data into the lines a one-page resume should actually print.

Stored sessions often contain location strings in the degree field, sentence
fragments parked on the company line, and skills split mid-phrase. Cleaning
happens here so an already-optimized session renders correctly without a
re-run.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from app.schemas.resume import OptimizedResume

_LOCATION_RE = re.compile(r"^[A-Z][A-Za-z.]+(?:\s+[A-Z][A-Za-z.]+)*,\s+[A-Z][A-Za-z.]+(?:\s+[A-Z][A-Za-z.]+)*$")
_DANGLING_RE = re.compile(
    r"\b(?:to|and|or|with|for|of|a|an|the|in|on|at|by|from|into|via|using|within|across|that|which)\.?$",
    re.IGNORECASE,
)
_NOISE_SKILLS = {
    "management", "patterns", "scripting", "metrics", "pipelines",
    "validation", "monitoring", "processing", "deployment", "workflows",
}
_SKILL_GROUPS: list[tuple[str, set[str]]] = [
    ("Languages", {"python", "java", "javascript", "typescript", "bash", "sql", "c++", "c#", "go", "rust", "r"}),
    ("Frameworks", {"pytorch", "tensorflow", "flask", "react", "django", "fastapi", "opencv", "node.js", "node"}),
    ("Infrastructure", {"docker", "kubernetes", "ansible", "linux", "git", "bash"}),
    ("Cloud", {"aws", "oci", "azure", "gcp", "grafana", "prometheus", "datadog"}),
    ("Networking", {"tcp/ip", "http/s", "http", "https", "dns", "rest", "firewall", "firewalls", "subnetting"}),
]


@dataclass
class EduLine:
    school: str
    detail: str
    dates: str


@dataclass
class JobLine:
    title: str
    meta: str
    dates: str
    bullets: list[str] = field(default_factory=list)


@dataclass
class ProjectLine:
    title: str
    bullets: list[str] = field(default_factory=list)


@dataclass
class PreparedResume:
    name: str
    contact: str
    contact_bits: list[str]
    education: list[EduLine]
    experience: list[JobLine]
    projects: list[ProjectLine]
    skill_rows: list[tuple[str, str]]
    certifications: str


def prepare(resume: OptimizedResume) -> PreparedResume:
    contact = resume.contact
    bits = []
    for raw in (contact.phone, contact.email, contact.location, contact.linkedin, contact.github, contact.portfolio):
        shown = _show_link(raw) if raw else ""
        if shown and shown not in bits:
            bits.append(shown)

    return PreparedResume(
        name=(contact.name or "Your Name").strip(),
        contact="  ·  ".join(bits),
        contact_bits=bits,
        education=[_edu(e) for e in resume.education],
        experience=[j for j in (_job(x) for x in resume.experience) if j.title],
        projects=[p for p in (_project(x) for x in resume.projects) if p.title],
        skill_rows=_skill_rows(list(resume.skills)),
        certifications=_certs(resume),
    )


def _show_link(value: str) -> str:
    text = value.strip()
    text = re.sub(r"^https?://", "", text, flags=re.IGNORECASE)
    text = re.sub(r"^www\.", "", text, flags=re.IGNORECASE)
    return text.rstrip("/")


def _place(value: str | None) -> str | None:
    if not value:
        return None
    text = value.strip().strip("—–- ")
    if not text or text[0].islower() or text.endswith(".") or _DANGLING_RE.search(text):
        return None
    if _LOCATION_RE.match(text) or ("," in text and len(text.split()) <= 5):
        return text
    return None


def _repair_bullet(text: str) -> str | None:
    text = re.sub(r"\s+", " ", text.strip().lstrip("•●►▸-–*·› ")).strip()
    if not text:
        return None
    while _DANGLING_RE.search(text):
        text = _DANGLING_RE.sub("", text).rstrip(" ,;:-")
    if len(text.split()) < 6 or not text[0].isupper():
        return None
    if text[-1] not in ".!?":
        text += "."
    return text


def _edu(edu) -> EduLine:
    degree = (edu.degree or "").strip()
    field = (edu.field_of_study or "").strip()
    location = _place(getattr(edu, "location", None))
    if _place(degree):
        location = location or degree
        degree = ""
    if _place(field):
        location = location or field
        field = ""
    if field and degree and field.lower() in degree.lower():
        field = ""
    detail_parts = [p for p in (degree, field, location) if p]
    if edu.gpa:
        detail_parts.append(f"GPA {edu.gpa}")
    dates = _dates(edu.start_date, edu.end_date, False)
    school = re.sub(r"\s{2,}", " ", (edu.institution or "").strip())
    return EduLine(school=school, detail="  ·  ".join(detail_parts), dates=dates)


def _job(job) -> JobLine:
    place = _place(job.location)
    meta = "  ·  ".join(p for p in (job.company, place) if p)
    bullets = []
    for raw in job.bullets:
        text = raw.optimized if getattr(raw, "optimized", None) else (
            raw.get("optimized") or raw.get("original") if isinstance(raw, dict) else str(raw)
        )
        fixed = _repair_bullet(text or "")
        if fixed and fixed not in bullets:
            bullets.append(fixed)
    return JobLine(
        title=(job.title or "").strip(),
        meta=meta,
        dates=_dates(job.start_date, job.end_date, job.is_current),
        bullets=bullets[:5],
    )


def _project(proj) -> ProjectLine:
    tech = [t.strip() for t in (proj.technologies or []) if t and t.strip()]
    title = (proj.name or "").strip()
    if tech:
        title = f"{title}  |  {', '.join(tech[:6])}"
    bullets = []
    desc = _repair_bullet(proj.description or "") if proj.description else None
    # A tagline that is itself a full sentence duplicates the bullets. Keep it
    # only when the project has nothing else to say.
    raw_bullets = list(proj.bullets or [])
    for raw in raw_bullets:
        fixed = _repair_bullet(str(raw))
        if fixed and fixed not in bullets:
            bullets.append(fixed)
    if desc and not bullets:
        bullets.append(desc)
    return ProjectLine(title=title, bullets=bullets[:4])


def _dates(start, end, current: bool) -> str:
    parts = []
    if start:
        parts.append(str(start))
    if end:
        parts.append(str(end))
    elif current or (start and not end):
        parts.append("Present")
    return " – ".join(parts)


def _clean_skill(skill: str) -> list[str]:
    text = skill.strip().strip("•|-")
    text = re.sub(r"\s+patterns$", "", text, flags=re.IGNORECASE)
    text = re.sub(r"-based\b.*$", "", text, flags=re.IGNORECASE).strip(" -")
    if not text:
        return []
    if len(text) < 2:
        return []
    if "/" in text and "http" not in text.lower():
        bits = [b.strip() for b in text.split("/") if b.strip()]
        # "Prometheus/Grafana" is two tools. "TCP/IP" and "HTTP/S" are one.
        if bits and all(len(b) > 4 and len(b.split()) <= 3 for b in bits):
            return [b for bit in bits for b in _clean_skill(bit)]
    if text.lower() in _NOISE_SKILLS:
        return []
    if len(text.split()) > 3:
        return []
    if re.search(r"\b(dashboard|pipeline|workflow|metric)s?\b", text, re.IGNORECASE):
        return []
    return [text]


def _skill_rows(skills: list[str]) -> list[tuple[str, str]]:
    cleaned: list[str] = []
    seen: set[str] = set()
    for skill in skills:
        for item in _clean_skill(skill):
            key = item.lower()
            if key in seen:
                continue
            # "Bash" wins over "Bash scripting" once both would land together.
            if any(key.startswith(other + " ") or other.startswith(key + " ") for other in seen):
                continue
            seen.add(key)
            cleaned.append(item)

    grouped: dict[str, list[str]] = {}
    other: list[str] = []
    for skill in cleaned:
        key = skill.lower()
        placed = False
        for label, words in _SKILL_GROUPS:
            if key in words or any(w in key for w in words if len(w) > 3):
                grouped.setdefault(label, []).append(skill)
                placed = True
                break
        if not placed:
            other.append(skill)
    if other and len(other) <= len(cleaned) / 2:
        grouped["Other"] = other
    elif other:
        grouped.setdefault("Tools", []).extend(other)

    rows = []
    for label, _words in _SKILL_GROUPS + [("Tools", set()), ("Other", set())]:
        items = grouped.get(label)
        if items:
            rows.append((label, ", ".join(items)))
    return rows


def _certs(resume: OptimizedResume) -> str:
    names = []
    for cert in resume.certifications:
        name = (cert.name or "").strip(" |•-")
        if name and name.lower() not in {n.lower() for n in names}:
            names.append(name)
    return "  ·  ".join(names)
