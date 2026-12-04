"""
Resume Optimizer
Rewrites and restructures resume content using a local LLM via Ollama.
Every rewrite is grounded in the original candidate text (no fabrication).
"""
import logging
import httpx
import json
import asyncio
import re
from typing import Optional

from app.core.config import settings
from app.schemas.resume import (
    CandidateProfile,
    JDAnalysis,
    MatchResults,
    OptimizedResume,
    OptimizedExperience,
    BulletChange,
    ContactInfo,
    Project,
    Education,
    Certification,
)

logger = logging.getLogger(__name__)

OLLAMA_TIMEOUT = 120.0  # seconds


# ─── Main Entry Point ────────────────────────────────────────────────────────

async def optimize_resume(
    profile: CandidateProfile,
    jd: JDAnalysis,
    match: MatchResults,
) -> OptimizedResume:
    optimized_summary = await _rewrite_summary(profile, jd)
    optimized_skills = _prioritize_skills(profile.skills, jd)
    optimized_experience = await _rewrite_experience(profile, jd)

    return OptimizedResume(
        contact=profile.contact,
        summary=optimized_summary,
        skills=optimized_skills,
        experience=optimized_experience,
        projects=_reorder_projects(profile.projects, jd),
        education=profile.education,
        certifications=profile.certifications,
        achievements=profile.achievements,
    )


# ─── Summary Rewriter ────────────────────────────────────────────────────────

async def _rewrite_summary(profile: CandidateProfile, jd: JDAnalysis) -> str:
    original_summary = profile.summary or _build_implicit_summary(profile)
    job_title = jd.job_title or "the target role"
    top_skills = ", ".join(jd.required_skills[:6])
    years = _estimate_years(profile)

    prompt = f"""You are a professional resume writer. Rewrite the summary below into 2 concise sentences.

STRICT RULES:
- Use ONLY facts from the original summary. Do not invent anything.
- Sentence 1: State the candidate's experience level, years, and job title they are targeting.
- Sentence 2: Name 2-3 of their strongest matching skills from: {top_skills}
- No buzzwords like "leverage", "synergy", "spearhead", "dynamic".
- Output ONLY the 2 sentences. No labels, no explanations, no bullet points.

Original summary:
{original_summary}

Target role: {job_title}"""

    result = await _call_ollama(prompt, max_tokens=120)
    if not result:
        return original_summary

    cleaned = _clean_output(result, max_sentences=2)
    return cleaned if cleaned else original_summary


# ─── Experience Rewriter ─────────────────────────────────────────────────────

async def _rewrite_experience(
    profile: CandidateProfile,
    jd: JDAnalysis,
) -> list[OptimizedExperience]:
    tasks = [_rewrite_single_job(job, jd) for job in profile.experience]
    return await asyncio.gather(*tasks)


async def _rewrite_single_job(job, jd: JDAnalysis) -> OptimizedExperience:
    optimized_bullets = await _rewrite_bullets(job.bullets, jd, job.title)
    return OptimizedExperience(
        company=job.company,
        title=job.title,
        start_date=job.start_date,
        end_date=job.end_date,
        location=job.location,
        is_current=job.is_current,
        bullets=optimized_bullets,
    )


async def _rewrite_bullets(
    bullets: list[str],
    jd: JDAnalysis,
    job_title: str,
) -> list[BulletChange]:
    if not bullets:
        return []

    # Only send bullets that are worth rewriting (at least 5 words)
    meaningful = [b for b in bullets if len(b.split()) >= 5]
    if not meaningful:
        return [BulletChange(original=b, optimized=b, change_type="unchanged") for b in bullets]

    numbered = "\n".join(f"{i+1}. {b}" for i, b in enumerate(meaningful))
    top_skills = ", ".join(jd.required_skills[:8])
    target_role = jd.job_title or "the target role"

    prompt = f"""You are a resume writer. Improve these {len(meaningful)} resume bullet points for a {target_role} role.

STRICT RULES:
- Output EXACTLY {len(meaningful)} bullets, numbered 1 to {len(meaningful)}.
- Each bullet MUST be ONE complete sentence ending with a period.
- Start each bullet with a past-tense action verb (e.g. Built, Developed, Designed, Led, Implemented).
- Use ONLY information already in the original bullet. Do not add metrics or facts not in the original.
- Do NOT restate dates, job titles, or role metadata — only technical achievements.
- Do NOT add new tools, technologies, or claims not in the original bullet.
- Naturally include relevant terms where they fit: {top_skills}
- No buzzwords: no "leveraged", "spearheaded", "synergized", "dynamic", "utilized".
- Each bullet: 15-25 words maximum.

Original bullets:
{numbered}

Rewritten bullets (output ONLY the numbered list, nothing else):"""

    result = await _call_ollama(prompt, max_tokens=len(meaningful) * 60)

    if not result:
        return [
            BulletChange(original=b, optimized=b, change_type="unchanged")
            for b in bullets if _is_valid_bullet(b)
        ]

    rewritten = _parse_numbered_list(result, expected_count=len(meaningful))

    # Build output — pair original with rewritten
    changes = []
    rewrite_idx = 0
    for original in bullets:
        if len(original.split()) < 5:
            if _is_valid_bullet(original):
                changes.append(BulletChange(original=original, optimized=original, change_type="unchanged"))
            continue
        if rewrite_idx < len(rewritten):
            optimized = rewritten[rewrite_idx]
            rewrite_idx += 1
            if _is_valid_bullet(optimized):
                change_type = "rewritten" if optimized != original else "unchanged"
                changes.append(BulletChange(original=original, optimized=optimized, change_type=change_type, evidence=original))
            elif _is_valid_bullet(original):
                changes.append(BulletChange(original=original, optimized=original, change_type="unchanged"))
        elif _is_valid_bullet(original):
            changes.append(BulletChange(original=original, optimized=original, change_type="unchanged"))

    return changes


# ─── Skill Prioritizer ───────────────────────────────────────────────────────

def _prioritize_skills(candidate_skills: list[str], jd: JDAnalysis) -> list[str]:
    jd_all = set(s.lower() for s in jd.required_skills + jd.preferred_skills)
    matched = [s for s in candidate_skills if s.lower() in jd_all]
    unmatched = [s for s in candidate_skills if s.lower() not in jd_all]
    return matched + unmatched


# ─── Project Reordering ──────────────────────────────────────────────────────

def _reorder_projects(projects: list[Project], jd: JDAnalysis) -> list[Project]:
    jd_keywords = set(k.lower() for k in jd.keywords + jd.required_skills)
    def relevance(proj: Project) -> int:
        text = (proj.description or "") + " ".join(proj.technologies) + " ".join(proj.bullets)
        return sum(1 for kw in jd_keywords if kw in text.lower())
    return sorted(projects, key=relevance, reverse=True)


# ─── Implicit Summary Builder ────────────────────────────────────────────────

def _build_implicit_summary(profile: CandidateProfile) -> str:
    name = profile.contact.name or "The candidate"
    exp_count = len(profile.experience)
    latest_role = profile.experience[0].title if profile.experience else "professional"
    top_skills = ", ".join(profile.skills[:4]) if profile.skills else "various technologies"
    return f"{name} is a {latest_role} with {exp_count} roles of experience. Skilled in {top_skills}."


def _estimate_years(profile: CandidateProfile) -> str:
    return f"{len(profile.experience)}+" if profile.experience else "several"


# ─── Output Validators & Cleaners ────────────────────────────────────────────

def _clean_output(text: str, max_sentences: int = 3) -> str:
    """Remove preamble, truncate to max_sentences, ensure completeness."""
    # Strip common LLM preamble
    for prefix in ["Here is", "Here's", "Sure", "Certainly", "Rewritten", "Summary:", "Result:"]:
        if text.strip().startswith(prefix):
            text = re.sub(r'^[^\n]*\n', '', text.strip(), count=1)

    text = text.strip().strip('"\'')

    # Split into sentences
    sentences = re.split(r'(?<=[.!?])\s+', text)
    sentences = [s.strip() for s in sentences if s.strip()]

    # Keep only complete sentences (must end with punctuation)
    complete = [s for s in sentences if s and s[-1] in '.!?'][:max_sentences]

    if not complete and sentences:
        # Try to rescue the first sentence even if incomplete
        first = sentences[0]
        if len(first.split()) >= 8:
            return first.rstrip() + "."
        return ""

    return " ".join(complete)


def _parse_numbered_list(text: str, expected_count: int) -> list[str]:
    """Extract numbered bullet items from LLM output."""
    lines = text.strip().split("\n")
    results = []

    for line in lines:
        line = line.strip()
        # Match "1. text", "1) text", "• text", "- text"
        m = re.match(r'^[\d]+[.)]\s+(.+)', line)
        if m:
            bullet = m.group(1).strip()
            bullet = _sanitize_bullet(bullet)
            if _is_valid_bullet(bullet):
                results.append(bullet)
        elif line.startswith(("-", "•", "*")) and len(line) > 5:
            bullet = line.lstrip("-•* ").strip()
            bullet = _sanitize_bullet(bullet)
            if _is_valid_bullet(bullet):
                results.append(bullet)

    # If we got fewer than expected, don't pad with garbage
    return results[:expected_count]


def _sanitize_bullet(text: str) -> str:
    """Clean up a single bullet string."""
    # Remove quotes
    text = text.strip().strip('"\'')
    # Ensure ends with period
    if text and text[-1] not in '.!?':
        text = text + '.'
    # Capitalise first letter
    if text:
        text = text[0].upper() + text[1:]
    return text


def _is_valid_bullet(text: str) -> bool:
    """Return False if the bullet looks like garbage."""
    if not text:
        return False
    words = text.split()
    # Too short
    if len(words) < 5:
        return False
    # Too long (model ran away)
    if len(words) > 50:
        return False
    # Incomplete word, or a clause cut off on a preposition ("retrieval to.")
    core = text.rstrip('.!? ')
    if re.search(r'\b\w{1,2}$', core):
        return False
    if re.search(
        r'\b(?:to|and|or|with|for|of|a|an|the|in|on|at|by|from|into|via|using|within|across|that|which)$',
        core,
        re.IGNORECASE,
    ):
        return False
    # Repeated word sequences (hallucination pattern)
    if re.search(r'(\b\w+\b)(?:\s+\1){3,}', text, re.IGNORECASE):
        return False
    # Contains LLM meta-commentary
    for bad in ["here is", "here's the", "rewritten", "bullet point", "as requested", "note:"]:
        if bad in text.lower():
            return False
    return True


# ─── Ollama Client ───────────────────────────────────────────────────────────

async def _call_ollama(prompt: str, max_tokens: int = 256) -> Optional[str]:
    url = f"{settings.ollama_base_url}/api/generate"
    payload = {
        "model": settings.ollama_model,
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": 0.2,       # low = more focused, less rambling
            "num_predict": max_tokens,
            "top_p": 0.9,
            "repeat_penalty": 1.2,    # penalise repetition
            "stop": ["\n\n\n", "###", "---"],  # stop before model starts new topic
        },
    }

    try:
        async with httpx.AsyncClient(timeout=OLLAMA_TIMEOUT) as client:
            response = await client.post(url, json=payload)
            response.raise_for_status()
            data = response.json()
            return data.get("response", "")
    except httpx.ConnectError:
        logger.warning("Ollama not reachable. Returning original content.")
        return None
    except Exception as e:
        logger.error(f"Ollama call failed: {e}")
        return None


# ─── Interview Questions Generator ──────────────────────────────────────────

async def generate_interview_questions(
    profile: CandidateProfile,
    jd: JDAnalysis,
) -> dict[str, list[str]]:
    skills_str = ", ".join((jd.required_skills + profile.skills)[:8])
    role = jd.job_title or "the target role"

    prompt = f"""Generate interview questions for a {role} candidate.
Candidate skills: {skills_str}

Output ONLY valid JSON in this exact format, nothing else:
{{
  "behavioral": ["question 1", "question 2", "question 3"],
  "technical": ["question 1", "question 2", "question 3"],
  "situational": ["question 1", "question 2"]
}}"""

    result = await _call_ollama(prompt, max_tokens=400)
    if not result:
        return {"behavioral": [], "technical": [], "situational": []}

    try:
        start = result.find("{")
        end = result.rfind("}") + 1
        return json.loads(result[start:end])
    except Exception:
        return {"behavioral": [], "technical": [], "situational": []}
