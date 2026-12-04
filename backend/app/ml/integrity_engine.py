"""
Integrity Engine
Validates every claim in the optimized resume against the original
to prevent hallucination and fabricated content.
"""
import re
import logging
from difflib import SequenceMatcher

from app.schemas.resume import (
    CandidateProfile,
    OptimizedResume,
    IntegrityReport,
    IntegrityViolation,
)

logger = logging.getLogger(__name__)

# Similarity threshold below which we flag a rewritten bullet as potentially fabricated
SIMILARITY_THRESHOLD = 0.35

# Patterns that indicate potential fabrication (metrics that may not be in original)
METRIC_PATTERNS = [
    re.compile(r"\b\d+(?:\.\d+)?%(?!\w)"),  # percentages
    re.compile(r"\$[\d,]+[kmb]?\b", re.IGNORECASE),  # dollar amounts
    re.compile(r"\b\d+[x]\b"),        # 10x, 5x improvements
    re.compile(r"\b\d+\s*(million|billion|thousand)\b", re.IGNORECASE),
]


def verify_resume(
    original: CandidateProfile,
    optimized: OptimizedResume,
) -> IntegrityReport:
    """
    Compare every section of the optimized resume against the original
    candidate profile. Flag anything that cannot be traced back to the source.
    """
    violations: list[IntegrityViolation] = []
    original_text = _build_original_corpus(original)

    # ── Verify Summary ──────────────────────────────────────────────────────
    if optimized.summary:
        summary_violations = _check_fabricated_metrics(
            "summary", optimized.summary, original_text
        )
        violations.extend(summary_violations)

    # ── Verify Skills ───────────────────────────────────────────────────────
    for skill in optimized.skills:
        if not _skill_in_original(skill, original):
            violations.append(IntegrityViolation(
                section="skills",
                item=skill,
                issue=f"Skill '{skill}' not found in original resume",
                severity="error",
            ))

    # ── Verify Experience Bullets ───────────────────────────────────────────
    original_bullets_flat = _collect_original_bullets(original)

    for exp in optimized.experience:
        for bullet_change in exp.bullets:
            if bullet_change.change_type == "unchanged":
                continue

            original_bullet = bullet_change.original
            optimized_bullet = bullet_change.optimized

            # Check semantic drift from original
            sim = _text_similarity(original_bullet, optimized_bullet)
            if sim < SIMILARITY_THRESHOLD:
                violations.append(IntegrityViolation(
                    section="experience",
                    item=optimized_bullet[:80],
                    issue=(
                        f"Rewritten bullet has low similarity ({sim:.0%}) to original: "
                        f"'{original_bullet[:60]}...'"
                    ),
                    severity="warning",
                ))

            # Check for metrics that weren't in the original
            for pattern in METRIC_PATTERNS:
                for m in pattern.finditer(optimized_bullet):
                    metric = m.group()
                    if metric not in original_bullet and metric not in original_text:
                        violations.append(IntegrityViolation(
                            section="experience",
                            item=optimized_bullet[:80],
                            issue=f"Metric '{metric}' cannot be verified in original resume",
                            severity="error",
                        ))

    # ── Verify Contact Info ─────────────────────────────────────────────────
    orig_contact = original.contact
    opt_contact = optimized.contact

    if opt_contact.email and opt_contact.email != orig_contact.email:
        violations.append(IntegrityViolation(
            section="contact",
            item=f"email: {opt_contact.email}",
            issue="Email differs from original resume",
            severity="error",
        ))

    errors = sum(1 for v in violations if v.severity == "error")
    warnings = sum(1 for v in violations if v.severity == "warning")

    return IntegrityReport(
        passed=errors == 0 and warnings == 0,
        violations=violations,
        warnings=warnings,
        errors=errors,
    )


# ─── Internal Helpers ────────────────────────────────────────────────────────

def _build_original_corpus(profile: CandidateProfile) -> str:
    """Flatten the entire original profile to a single text string."""
    parts = [
        profile.summary or "",
        " ".join(profile.skills),
        " ".join(profile.achievements),
    ]
    for job in profile.experience:
        parts.append(f"{job.title} {job.company}")
        parts.extend(job.bullets)
    for edu in profile.education:
        parts.append(f"{edu.degree} {edu.institution}")
    for proj in profile.projects:
        parts.append(proj.description or "")
        parts.extend(proj.bullets)
    return " ".join(parts).lower()


def _collect_original_bullets(profile: CandidateProfile) -> list[str]:
    bullets = []
    for job in profile.experience:
        bullets.extend(job.bullets)
    return bullets


def _skill_in_original(skill: str, profile: CandidateProfile) -> bool:
    """Check if the skill appeared anywhere in the original profile."""
    skill_lower = skill.lower()
    original_text = _build_original_corpus(profile)
    return skill_lower in original_text


def _check_fabricated_metrics(
    section: str, text: str, original_corpus: str
) -> list[IntegrityViolation]:
    violations = []
    for pattern in METRIC_PATTERNS:
        for m in pattern.finditer(text):
            metric = m.group()
            if metric not in original_corpus:
                violations.append(IntegrityViolation(
                    section=section,
                    item=text[:80],
                    issue=f"Metric '{metric}' not found in original resume",
                    severity="error",
                ))
    return violations


def _text_similarity(a: str, b: str) -> float:
    """Return 0–1 character-level similarity ratio."""
    return SequenceMatcher(None, a.lower(), b.lower()).ratio()
