"""
Resume Optimizer
Rewrites resume content using the configured LLM (Ollama or HuggingFace).
Every rewrite is grounded in the original candidate text — no fabrication.
"""
import logging
import json
import asyncio
import re
from typing import Optional

from app.ml.llm_client import llm_generate
from app.schemas.resume import (
    CandidateProfile, JDAnalysis, MatchResults,
    OptimizedResume, OptimizedExperience, BulletChange,
    Project, Education, Certification,
)

logger = logging.getLogger(__name__)


# ─── Main Entry Point ─────────────────────────────────────────────────────────

async def optimize_resume(
    profile: CandidateProfile,
    jd: JDAnalysis,
    match: MatchResults,
) -> OptimizedResume:
    optimized_summary    = await _rewrite_summary(profile, jd)
    optimized_skills     = _prioritize_skills(profile.skills, jd)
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


# ─── Summary ──────────────────────────────────────────────────────────────────

async def _rewrite_summary(profile: CandidateProfile, jd: JDAnalysis) -> str:
    original = profile.summary or _build_implicit_summary(profile)
    top_skills = ", ".join(jd.required_skills[:6])
    role = jd.job_title or "the target role"

    prompt = f"""You are a professional resume writer. Rewrite the summary below into 2 concise sentences.

STRICT RULES:
- Use ONLY facts from the original summary. Do not invent anything.
- Sentence 1: State the candidate's experience level and job title they are targeting.
- Sentence 2: Name 2-3 of their strongest matching skills from: {top_skills}
- No buzzwords like "leverage", "synergy", "spearhead", "dynamic".
- Output ONLY the 2 sentences. No labels, no explanations, no bullet points.

Original summary:
{original}

Target role: {role}"""

    result = await llm_generate(prompt, max_tokens=120)
    if not result:
        return original

    cleaned = _clean_output(result, max_sentences=2)
    return cleaned if cleaned else original


# ─── Experience ───────────────────────────────────────────────────────────────

async def _rewrite_experience(
    profile: CandidateProfile,
    jd: JDAnalysis,
) -> list[OptimizedExperience]:
    tasks = [_rewrite_single_job(job, jd) for job in profile.experience]
    return await asyncio.gather(*tasks)


async def _rewrite_single_job(job, jd: JDAnalysis) -> OptimizedExperience:
    bullets = await _rewrite_bullets(job.bullets, jd, job.title)
    return OptimizedExperience(
        company=job.company,
        title=job.title,
        start_date=job.start_date,
        end_date=job.end_date,
        location=job.location,
        is_current=job.is_current,
        bullets=bullets,
    )


async def _rewrite_bullets(
    bullets: list[str],
    jd: JDAnalysis,
    job_title: str,
) -> list[BulletChange]:
    if not bullets:
        return []

    meaningful = [b for b in bullets if len(b.split()) >= 5]
    if not meaningful:
        return [BulletChange(original=b, optimized=b, change_type="unchanged") for b in bullets]

    numbered     = "\n".join(f"{i+1}. {b}" for i, b in enumerate(meaningful))
    top_skills   = ", ".join(jd.required_skills[:8])
    target_role  = jd.job_title or "the target role"
    n            = len(meaningful)

    prompt = f"""You are a resume writer. Improve these {n} resume bullet points for a {target_role} role.

STRICT RULES:
- Output EXACTLY {n} bullets, numbered 1 to {n}.
- Each bullet MUST be ONE complete sentence ending with a period.
- Start each bullet with a past-tense action verb (Built, Developed, Designed, Led, Implemented, etc.).
- Use ONLY information already in the original bullet. Do not add metrics or facts not present.
- Do NOT restate dates, job titles, or role metadata — only technical achievements.
- Do NOT add new tools or technologies not mentioned in the originals.
- Naturally include relevant terms where they fit: {top_skills}
- No buzzwords: no "leveraged", "spearheaded", "synergized", "dynamic", "utilized".
- 15–25 words per bullet maximum.

Original bullets:
{numbered}

Rewritten bullets (output ONLY the numbered list, nothing else):"""

    result = await llm_generate(prompt, max_tokens=n * 60)
    if not result:
        return [BulletChange(original=b, optimized=b, change_type="unchanged") for b in bullets]

    rewritten = _parse_numbered_list(result, expected_count=n)

    changes = []
    rewrite_idx = 0
    for original in bullets:
        if len(original.split()) < 5:
            changes.append(BulletChange(original=original, optimized=original, change_type="unchanged"))
        else:
            if rewrite_idx < len(rewritten):
                optimized = rewritten[rewrite_idx]
                rewrite_idx += 1
                if _is_valid_bullet(optimized):
                    change_type = "rewritten" if optimized != original else "unchanged"
                    changes.append(BulletChange(original=original, optimized=optimized,
                                                change_type=change_type, evidence=original))
                else:
                    changes.append(BulletChange(original=original, optimized=original,
                                                change_type="unchanged"))
            else:
                changes.append(BulletChange(original=original, optimized=original,
                                            change_type="unchanged"))
    return changes


# ─── Skill Prioritiser ────────────────────────────────────────────────────────

def _prioritize_skills(candidate_skills: list[str], jd: JDAnalysis) -> list[str]:
    jd_all   = {s.lower() for s in jd.required_skills + jd.preferred_skills}
    matched  = [s for s in candidate_skills if s.lower() in jd_all]
    unmatched = [s for s in candidate_skills if s.lower() not in jd_all]
    return matched + unmatched


# ─── Project Reorder ──────────────────────────────────────────────────────────

def _reorder_projects(projects: list[Project], jd: JDAnalysis) -> list[Project]:
    kw = {k.lower() for k in jd.keywords + jd.required_skills}
    def score(p: Project) -> int:
        txt = (p.description or "") + " ".join(p.technologies) + " ".join(p.bullets)
        return sum(1 for k in kw if k in txt.lower())
    return sorted(projects, key=score, reverse=True)


# ─── Implicit Summary ─────────────────────────────────────────────────────────

def _build_implicit_summary(profile: CandidateProfile) -> str:
    role   = profile.experience[0].title if profile.experience else "professional"
    skills = ", ".join(profile.skills[:4]) if profile.skills else "various technologies"
    exp    = len(profile.experience)
    return f"{role} with {exp} roles of experience. Skilled in {skills}."


# ─── Interview Questions ──────────────────────────────────────────────────────

async def generate_interview_questions(
    profile: CandidateProfile,
    jd: JDAnalysis,
) -> dict[str, list[str]]:
    skills = ", ".join((jd.required_skills + profile.skills)[:8])
    role   = jd.job_title or "the target role"

    prompt = f"""Generate interview questions for a {role} candidate.
Candidate skills: {skills}

Output ONLY valid JSON in this exact format, nothing else:
{{
  "behavioral": ["question 1", "question 2", "question 3"],
  "technical": ["question 1", "question 2", "question 3"],
  "situational": ["question 1", "question 2"]
}}"""

    result = await llm_generate(prompt, max_tokens=400)
    if not result:
        return {"behavioral": [], "technical": [], "situational": []}

    try:
        start = result.find("{")
        end   = result.rfind("}") + 1
        return json.loads(result[start:end])
    except Exception:
        return {"behavioral": [], "technical": [], "situational": []}


# ─── Output Cleaners ──────────────────────────────────────────────────────────

def _clean_output(text: str, max_sentences: int = 3) -> str:
    for prefix in ["Here is", "Here's", "Sure", "Certainly", "Rewritten", "Summary:", "Result:"]:
        if text.strip().startswith(prefix):
            text = re.sub(r'^[^\n]*\n', '', text.strip(), count=1)
    text = text.strip().strip('"\'')
    sentences = re.split(r'(?<=[.!?])\s+', text)
    complete  = [s.strip() for s in sentences if s.strip() and s.strip()[-1] in '.!?'][:max_sentences]
    if not complete and sentences:
        first = sentences[0]
        if len(first.split()) >= 8:
            return first.rstrip() + "."
        return ""
    return " ".join(complete)


def _parse_numbered_list(text: str, expected_count: int) -> list[str]:
    lines   = text.strip().split("\n")
    results = []
    for line in lines:
        line = line.strip()
        m = re.match(r'^[\d]+[.)]\s+(.+)', line)
        if m:
            bullet = _sanitize_bullet(m.group(1).strip())
            if _is_valid_bullet(bullet):
                results.append(bullet)
        elif line.startswith(("-", "•", "*", "›")) and len(line) > 5:
            bullet = _sanitize_bullet(line.lstrip("-•*› ").strip())
            if _is_valid_bullet(bullet):
                results.append(bullet)
    return results[:expected_count]


def _sanitize_bullet(text: str) -> str:
    text = text.strip().strip('"\'')
    if text and text[-1] not in '.!?':
        text += '.'
    if text:
        text = text[0].upper() + text[1:]
    return text


def _is_valid_bullet(text: str) -> bool:
    if not text:
        return False
    words = text.split()
    if len(words) < 5 or len(words) > 50:
        return False
    if re.search(r'\b\w{1,2}$', text.rstrip('.!?')):
        return False
    if re.search(r'(\b\w+\b)(?:\s+\1){3,}', text, re.IGNORECASE):
        return False
    for bad in ["here is", "here's the", "rewritten", "bullet point", "as requested", "note:"]:
        if bad in text.lower():
            return False
    return True
