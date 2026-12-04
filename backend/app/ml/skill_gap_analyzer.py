"""
Skill Gap Analyzer
Identifies skills the candidate is missing and provides recommendations.
"""
from app.schemas.resume import CandidateProfile, JDAnalysis, MatchResults


def analyze_skill_gaps(
    profile: CandidateProfile,
    jd: JDAnalysis,
    match: MatchResults,
) -> dict:
    """
    Returns:
      - critical_gaps: required skills completely absent from the candidate profile
      - recommended_improvements: preferred skills that would strengthen the application
      - transferable_skills: candidate skills not in JD but potentially relevant
      - learning_resources: placeholder for future course/resource recommendations
    """
    candidate_skills_lower = {s.lower() for s in profile.skills}
    all_original_text = _build_all_text(profile).lower()

    # Required skills that are completely absent
    critical_gaps = [
        skill for skill in jd.required_skills
        if skill.lower() not in all_original_text
    ]

    # Preferred skills absent from candidate
    recommended_improvements = [
        skill for skill in jd.preferred_skills
        if skill.lower() not in all_original_text
    ]

    # Candidate skills not in JD but potentially transferable
    jd_all_lower = {s.lower() for s in jd.required_skills + jd.preferred_skills + jd.keywords}
    transferable_skills = [
        s for s in profile.skills
        if s.lower() not in jd_all_lower
    ][:10]  # limit to top 10

    return {
        "critical_gaps": critical_gaps,
        "recommended_improvements": recommended_improvements,
        "transferable_skills": transferable_skills,
        "match_percentage": match.overall_score,
        "summary": _build_gap_summary(critical_gaps, recommended_improvements, match.overall_score),
    }


def _build_gap_summary(
    critical_gaps: list[str],
    recommended: list[str],
    score: float,
) -> str:
    if not critical_gaps:
        return f"Strong match ({score:.0f}%). No critical skill gaps identified."
    top_gaps = ", ".join(critical_gaps[:3])
    return (
        f"Match score: {score:.0f}%. "
        f"Key missing required skills: {top_gaps}. "
        f"{len(recommended)} preferred skills could strengthen this application."
    )


def _build_all_text(profile: CandidateProfile) -> str:
    parts = [profile.summary or "", " ".join(profile.skills)]
    for job in profile.experience:
        parts.append(f"{job.title} {job.company}")
        parts.extend(job.bullets)
        parts.extend(job.technologies)
    for proj in profile.projects:
        parts.extend(proj.technologies)
        parts.extend(proj.bullets)
    for cert in profile.certifications:
        parts.append(cert.name)
    return " ".join(parts)
