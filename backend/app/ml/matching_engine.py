"""
Matching Engine
Computes lightweight lexical similarity between a CandidateProfile and JDAnalysis.
"""
import math
import re
from collections import Counter

from app.core.config import settings
from app.schemas.resume import (
    CandidateProfile,
    JDAnalysis,
    MatchResults,
    SkillMatch,
)

_TOKEN_RE = re.compile(r"[a-z0-9]+(?:[+#.][a-z0-9]+)*|[+#]+", re.IGNORECASE)


def compute_match(profile: CandidateProfile, jd: JDAnalysis) -> MatchResults:
    """
    Compute overall and per-dimension match scores between a candidate
    and a job description without loading large ML runtimes.
    """
    threshold = settings.similarity_threshold

    all_jd_skills = list(set(jd.required_skills + jd.preferred_skills))
    skill_matches = _match_skill_lists(profile.skills, all_jd_skills, threshold)
    matched_count = sum(1 for match in skill_matches if match.matched)
    skill_match_score = (
        matched_count / len(all_jd_skills) * 100 if all_jd_skills else 0.0
    )

    missing_skills = [
        match.skill
        for match in skill_matches
        if not match.matched and match.skill in jd.required_skills
    ]

    candidate_exp_text = _build_experience_text(profile)
    jd_resp_text = " ".join(jd.responsibilities)
    exp_score = _similarity_score(candidate_exp_text, jd_resp_text) if jd_resp_text else 0.0

    matching_experience = []
    if profile.experience:
        for job in profile.experience:
            role_text = f"{job.title} {job.company} " + " ".join(job.bullets)
            score = _similarity_score(role_text, jd_resp_text) if jd_resp_text else 0.0
            if score / 100 >= threshold:
                matching_experience.append(f"{job.title} at {job.company}")

    edu_score = _compute_education_score(profile, jd)

    candidate_text = _build_full_candidate_text(profile).lower()
    kw_hits = sum(1 for keyword in jd.keywords if keyword.lower() in candidate_text)
    keyword_coverage = kw_hits / len(jd.keywords) * 100 if jd.keywords else 0.0

    overall = (
        skill_match_score * 0.40
        + exp_score * 0.35
        + edu_score * 0.15
        + keyword_coverage * 0.10
    )

    return MatchResults(
        overall_score=round(overall, 1),
        skill_match_score=round(skill_match_score, 1),
        experience_match_score=round(exp_score, 1),
        education_match_score=round(edu_score, 1),
        keyword_coverage=round(keyword_coverage, 1),
        matched_skills=skill_matches,
        missing_skills=missing_skills,
        matching_experience=matching_experience,
    )


def _match_skill_lists(
    candidate_skills: list[str],
    jd_skills: list[str],
    threshold: float,
) -> list[SkillMatch]:
    """For each JD skill, find the best lexical match among candidate skills."""
    results = []
    for jd_skill in jd_skills:
        similarities = [
            _similarity_score(jd_skill, candidate_skill) / 100
            for candidate_skill in candidate_skills
        ]
        best_idx = max(range(len(similarities)), key=similarities.__getitem__) if similarities else None
        best_score = similarities[best_idx] if best_idx is not None else 0.0
        matched = best_score >= threshold
        results.append(SkillMatch(
            skill=jd_skill,
            matched=matched,
            similarity_score=round(best_score, 3),
            matched_to=candidate_skills[best_idx] if matched and best_idx is not None else None,
        ))
    return results


def _similarity_score(text_a: str, text_b: str) -> float:
    """Return 0–100 cosine similarity between token-frequency vectors."""
    tokens_a = Counter(_TOKEN_RE.findall(text_a.lower()))
    tokens_b = Counter(_TOKEN_RE.findall(text_b.lower()))
    if not tokens_a or not tokens_b:
        return 0.0

    shared = tokens_a.keys() & tokens_b.keys()
    dot_product = sum(tokens_a[token] * tokens_b[token] for token in shared)
    magnitude_a = math.sqrt(sum(count * count for count in tokens_a.values()))
    magnitude_b = math.sqrt(sum(count * count for count in tokens_b.values()))
    return dot_product / (magnitude_a * magnitude_b) * 100


def _compute_education_score(profile: CandidateProfile, jd: JDAnalysis) -> float:
    """Simple rule-based education matching."""
    if not jd.education_requirement:
        return 75.0

    req_lower = jd.education_requirement.lower()
    for edu in profile.education:
        degree_text = f"{edu.degree or ''} {edu.field_of_study or ''}".lower()
        if any(kw in degree_text for kw in ["master", "ms", "m.s.", "mtech"]):
            return 100.0
        if any(kw in degree_text for kw in ["bachelor", "bs", "b.s.", "btech", "be"]):
            if "master" not in req_lower and "phd" not in req_lower:
                return 100.0
            return 70.0
    return 40.0


def _build_experience_text(profile: CandidateProfile) -> str:
    parts = []
    for job in profile.experience:
        parts.append(f"{job.title} {job.company}")
        parts.extend(job.bullets)
    return " ".join(parts)


def _build_full_candidate_text(profile: CandidateProfile) -> str:
    parts = [profile.summary or ""]
    parts.extend(profile.skills)
    parts.append(_build_experience_text(profile))
    for edu in profile.education:
        parts.append(f"{edu.degree} {edu.institution}")
    for proj in profile.projects:
        parts.append(proj.description or "")
        parts.extend(proj.bullets)
    return " ".join(parts)
