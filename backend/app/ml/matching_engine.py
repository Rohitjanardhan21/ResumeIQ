"""
Matching Engine
Computes semantic similarity between a CandidateProfile and JDAnalysis
using Sentence Transformers.
"""
import logging
from functools import lru_cache
from typing import Optional

from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity
import numpy as np

from app.core.config import settings
from app.schemas.resume import (
    CandidateProfile,
    JDAnalysis,
    MatchResults,
    SkillMatch,
)

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def _get_model() -> SentenceTransformer:
    """Load the sentence transformer model once and cache it."""
    logger.info(f"Loading sentence transformer: {settings.sentence_transformer_model}")
    return SentenceTransformer(settings.sentence_transformer_model)


def compute_match(profile: CandidateProfile, jd: JDAnalysis) -> MatchResults:
    """
    Compute overall and per-dimension match scores between a candidate
    and a job description.
    """
    model = _get_model()
    threshold = settings.similarity_threshold

    # ── Skill Matching ──────────────────────────────────────────────────────
    all_jd_skills = list(set(jd.required_skills + jd.preferred_skills))
    candidate_skills = profile.skills

    skill_matches = _match_skill_lists(
        candidate_skills, all_jd_skills, model, threshold
    )
    matched_count = sum(1 for sm in skill_matches if sm.matched)
    skill_match_score = (matched_count / len(all_jd_skills) * 100) if all_jd_skills else 0.0

    missing_skills = [
        sm.skill for sm in skill_matches
        if not sm.matched and sm.skill in jd.required_skills
    ]

    # ── Experience Matching ─────────────────────────────────────────────────
    candidate_exp_text = _build_experience_text(profile)
    jd_resp_text = " ".join(jd.responsibilities)
    exp_score = _semantic_score(candidate_exp_text, jd_resp_text, model) if jd_resp_text else 0.0

    matching_experience = []
    if profile.experience:
        for job in profile.experience:
            role_text = f"{job.title} {job.company} " + " ".join(job.bullets)
            score = _semantic_score(role_text, jd_resp_text, model) if jd_resp_text else 0.0
            if score > threshold:
                matching_experience.append(f"{job.title} at {job.company}")

    # ── Education Matching ──────────────────────────────────────────────────
    edu_score = _compute_education_score(profile, jd)

    # ── Keyword Coverage ────────────────────────────────────────────────────
    candidate_text = _build_full_candidate_text(profile).lower()
    kw_hits = sum(1 for kw in jd.keywords if kw.lower() in candidate_text)
    keyword_coverage = (kw_hits / len(jd.keywords) * 100) if jd.keywords else 0.0

    # ── Overall Score (weighted) ────────────────────────────────────────────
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


# ─── Internal Helpers ────────────────────────────────────────────────────────

def _match_skill_lists(
    candidate_skills: list[str],
    jd_skills: list[str],
    model: SentenceTransformer,
    threshold: float,
) -> list[SkillMatch]:
    """For each JD skill, find the best matching candidate skill semantically."""
    if not jd_skills:
        return []

    if not candidate_skills:
        return [SkillMatch(skill=s, matched=False, similarity_score=0.0) for s in jd_skills]

    jd_embeddings = model.encode(jd_skills, convert_to_numpy=True)
    cand_embeddings = model.encode(candidate_skills, convert_to_numpy=True)

    # (n_jd, n_cand) similarity matrix
    sim_matrix = cosine_similarity(jd_embeddings, cand_embeddings)

    results = []
    for i, jd_skill in enumerate(jd_skills):
        best_idx = int(np.argmax(sim_matrix[i]))
        best_score = float(sim_matrix[i][best_idx])
        matched = best_score >= threshold
        results.append(SkillMatch(
            skill=jd_skill,
            matched=matched,
            similarity_score=round(best_score, 3),
            matched_to=candidate_skills[best_idx] if matched else None,
        ))

    return results


def _semantic_score(text_a: str, text_b: str, model: SentenceTransformer) -> float:
    """Return 0–100 cosine similarity between two text passages."""
    if not text_a.strip() or not text_b.strip():
        return 0.0
    embeddings = model.encode([text_a[:512], text_b[:512]], convert_to_numpy=True)
    score = float(cosine_similarity([embeddings[0]], [embeddings[1]])[0][0])
    return round(max(0.0, score) * 100, 1)


def _compute_education_score(profile: CandidateProfile, jd: JDAnalysis) -> float:
    """Simple rule-based education matching."""
    if not jd.education_requirement:
        return 75.0  # neutral if JD doesn't specify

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
