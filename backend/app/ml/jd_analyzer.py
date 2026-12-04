"""
JD Analyzer
Extracts structured requirements from a raw Job Description text.
"""
import re
import logging
from typing import Optional

from app.schemas.resume import JDAnalysis

logger = logging.getLogger(__name__)

# Section header patterns in JDs
JD_SECTION_RE = re.compile(
    r"(requirements?|qualifications?|responsibilities?|what you.ll do"
    r"|preferred|nice to have|must have|skills?|about the role|overview)",
    re.IGNORECASE,
)

EXPERIENCE_LEVEL_RE = re.compile(
    r"\b(entry[- ]level|junior|mid[- ]level|senior|lead|principal|staff)\b",
    re.IGNORECASE,
)

YEARS_EXP_RE = re.compile(r"(\d+)\+?\s*years?\s*(of\s*)?(experience|exp)", re.IGNORECASE)

EDUCATION_REQ_RE = re.compile(
    r"(bachelor|master|phd|doctorate|b\.?s\.?|m\.?s\.?|b\.?e\.?|b\.?tech|m\.?tech)[^.\n]*",
    re.IGNORECASE,
)

BULLET_RE = re.compile(r"^[\s•●►▸\-–*·]+")


def analyze_job_description(jd_text: str) -> JDAnalysis:
    """Parse a JD text into a structured JDAnalysis."""
    sections = _split_jd_sections(jd_text)

    required_skills = _extract_skills(
        sections.get("requirements", "") + "\n" + sections.get("must have", "")
    )
    preferred_skills = _extract_skills(
        sections.get("preferred", "") + "\n" + sections.get("nice to have", "")
    )
    responsibilities = _extract_bullets(sections.get("responsibilities", ""))
    qualifications = _extract_bullets(sections.get("qualifications", ""))

    # Fallback: if sections not found, try extracting from full text
    if not required_skills:
        required_skills = _extract_skills_heuristic(jd_text)

    job_title = _extract_job_title(jd_text)
    experience_level = _extract_experience_level(jd_text)
    education_req = _extract_education_requirement(jd_text)
    keywords = _extract_keywords(jd_text)

    return JDAnalysis(
        job_title=job_title,
        required_skills=required_skills,
        preferred_skills=preferred_skills,
        responsibilities=responsibilities,
        qualifications=qualifications,
        keywords=keywords,
        experience_level=experience_level,
        education_requirement=education_req,
    )


# ─── Internal Helpers ────────────────────────────────────────────────────────

def _split_jd_sections(text: str) -> dict[str, str]:
    """Split JD text into labelled sections."""
    lines = text.split("\n")
    sections: dict[str, list[str]] = {"intro": []}
    current = "intro"

    for line in lines:
        clean = line.strip()
        m = JD_SECTION_RE.match(clean.lower())
        if m and len(clean) < 60:
            current = clean.lower().strip(":").strip()
            sections.setdefault(current, [])
        else:
            sections.setdefault(current, []).append(clean)

    return {k: "\n".join(v) for k, v in sections.items()}


def _extract_bullets(text: str) -> list[str]:
    """Extract bullet-point items from a text block."""
    items = []
    for line in text.split("\n"):
        clean = BULLET_RE.sub("", line).strip()
        if clean and len(clean.split()) >= 3:
            items.append(clean)
    return items


def _extract_skills(text: str) -> list[str]:
    """Extract skill-like tokens from a requirements block."""
    skills = set()
    for line in text.split("\n"):
        clean = BULLET_RE.sub("", line).strip()
        if not clean:
            continue
        # Short lines (< 8 words) are likely skill items
        words = clean.split()
        if len(words) <= 8:
            # Split on commas and slashes too
            for part in re.split(r"[,/]", clean):
                part = part.strip()
                if 1 < len(part) < 50:
                    skills.add(part)
        # Extract tech tokens from longer requirement sentences
        for token in re.findall(r"\b[A-Za-z][A-Za-z0-9+#.\-]{1,25}\b", clean):
            if _looks_like_tech(token):
                skills.add(token)
    return list(skills)


def _extract_skills_heuristic(text: str) -> list[str]:
    """Extract technology and skill mentions from anywhere in the JD."""
    skills = set()
    for token in re.findall(r"\b[A-Za-z][A-Za-z0-9+#.\-]{1,25}\b", text):
        if _looks_like_tech(token):
            skills.add(token)
    return list(skills)


TECH_TOKENS = {
    "python", "javascript", "typescript", "java", "c++", "c#", "go", "rust",
    "react", "reactjs", "angular", "vue", "vuejs", "node", "nodejs", "express",
    "fastapi", "django", "flask", "spring", "rails", "laravel",
    "docker", "kubernetes", "k8s", "aws", "azure", "gcp", "terraform",
    "git", "github", "gitlab", "ci/cd", "jenkins", "github actions",
    "postgresql", "mysql", "mongodb", "redis", "kafka", "rabbitmq",
    "elasticsearch", "spark", "hadoop", "airflow",
    "tensorflow", "pytorch", "sklearn", "scikit-learn", "pandas", "numpy",
    "sql", "nosql", "graphql", "rest", "api", "microservices", "linux",
    "html", "css", "sass", "webpack", "vite",
    "ml", "ai", "nlp", "cv", "llm",
}


def _looks_like_tech(token: str) -> bool:
    return token.lower() in TECH_TOKENS or bool(
        re.match(r"^[A-Z][a-z]*[A-Z]", token)  # CamelCase like TypeScript, MongoDB
    )


def _extract_job_title(text: str) -> Optional[str]:
    """Heuristic: job title is usually in the first 3 lines."""
    for line in text.split("\n")[:5]:
        clean = line.strip()
        if clean and 2 <= len(clean.split()) <= 8:
            if not re.search(r"@|http|Inc\.|Ltd\.", clean):
                return clean
    return None


def _extract_experience_level(text: str) -> Optional[str]:
    m = EXPERIENCE_LEVEL_RE.search(text)
    if m:
        return m.group(1).lower()
    years_m = YEARS_EXP_RE.search(text)
    if years_m:
        years = int(years_m.group(1))
        if years <= 1:
            return "entry-level"
        elif years <= 3:
            return "mid-level"
        else:
            return "senior"
    return None


def _extract_education_requirement(text: str) -> Optional[str]:
    m = EDUCATION_REQ_RE.search(text)
    return m.group(0).strip() if m else None


def _extract_keywords(text: str) -> list[str]:
    """Return high-frequency meaningful words as ATS keywords."""
    # Remove common stop words
    stop = {
        "the", "a", "an", "and", "or", "in", "on", "at", "to", "of", "for",
        "with", "you", "we", "is", "are", "will", "be", "have", "has", "that",
        "this", "our", "your", "their", "as", "by", "from", "it", "its",
        "not", "do", "if", "can", "who", "about", "more", "all", "also",
    }
    tokens = re.findall(r"\b[a-zA-Z][a-zA-Z0-9+#.\-]{2,}\b", text.lower())
    freq: dict[str, int] = {}
    for t in tokens:
        if t not in stop:
            freq[t] = freq.get(t, 0) + 1
    # Return top-30 by frequency
    sorted_kw = sorted(freq.items(), key=lambda x: x[1], reverse=True)
    return [kw for kw, _ in sorted_kw[:30]]
