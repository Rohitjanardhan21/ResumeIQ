"""
Basic unit tests for the ResumeIQ ML pipeline.
Run with: pytest backend/tests/ -v
"""
import pytest
from app.ml.jd_analyzer import analyze_job_description
from app.ml.candidate_profiler import build_candidate_profile
from app.ml.integrity_engine import verify_resume
from app.ml.matching_engine import compute_match
from app.schemas.resume import (
    CandidateProfile,
    JDAnalysis,
    OptimizedResume,
    ContactInfo,
)


SAMPLE_JD = """
Senior Python Developer

We are looking for an experienced Senior Python Developer to join our team.

Requirements:
- 5+ years of Python development experience
- Strong knowledge of FastAPI or Django
- Experience with PostgreSQL and Redis
- Docker and Kubernetes knowledge
- REST API design and development

Preferred:
- Experience with machine learning frameworks
- Knowledge of AWS or GCP
- Familiarity with CI/CD pipelines

Responsibilities:
- Design and implement scalable backend services
- Collaborate with frontend engineers on API design
- Write clean, well-tested code
"""

SAMPLE_RESUME = """
John Doe
john@example.com | +1-555-0100 | San Francisco, CA
linkedin.com/in/johndoe | github.com/johndoe

Summary
Experienced software engineer with 6 years of Python development.

Skills
Python, FastAPI, Django, PostgreSQL, Docker, Redis, Git, Linux, REST APIs

Work Experience
Senior Software Engineer | Acme Corp
January 2021 – Present
- Developed RESTful APIs using FastAPI serving 1M+ requests/day
- Designed PostgreSQL schemas for high-performance data access
- Containerized applications using Docker and deployed to Kubernetes

Software Engineer | StartupXYZ
June 2018 – December 2020
- Built Django web applications with PostgreSQL backends
- Implemented Redis caching to improve response times
- Participated in CI/CD pipeline setup using GitHub Actions

Education
B.S. Computer Science
University of California, Berkeley
2014 – 2018
"""


def test_jd_analyzer():
    jd = analyze_job_description(SAMPLE_JD)
    assert jd is not None
    assert len(jd.required_skills) > 0
    assert "Python" in jd.required_skills or any("python" in s.lower() for s in jd.required_skills)


def test_candidate_profiler():
    profile = build_candidate_profile(SAMPLE_RESUME)
    assert profile.contact.email == "john@example.com"
    assert len(profile.skills) > 0
    assert len(profile.experience) >= 1


def test_candidate_profiler_extracts_known_skills_without_skills_section():
    profile = build_candidate_profile("Experienced developer with Python, C++, and FastAPI.")
    assert {"python", "c++", "fastapi"}.issubset({skill.lower() for skill in profile.skills})


def test_matching_engine_scores_skills_without_external_models():
    profile = CandidateProfile(skills=["Python"])
    jd = JDAnalysis(required_skills=["Python", "FastAPI"])

    match = compute_match(profile, jd)

    assert match.skill_match_score == 50
    assert match.missing_skills == ["FastAPI"]


def test_integrity_engine_no_fabrication():
    """Integrity engine should pass when optimized resume stays true to original."""
    profile = build_candidate_profile(SAMPLE_RESUME)

    # Simulate a benign optimized resume — no new metrics invented
    optimized = OptimizedResume(
        contact=profile.contact,
        summary="Experienced Python developer with 6 years building scalable APIs using FastAPI and Django.",
        skills=profile.skills[:5],
        experience=[],
        projects=[],
        education=profile.education,
        certifications=[],
        achievements=[],
    )

    report = verify_resume(profile, optimized)
    assert report.errors == 0  # No fabrication errors


def test_integrity_engine_catches_fabricated_metric():
    """Integrity engine should flag a metric that wasn't in the original."""
    profile = build_candidate_profile(SAMPLE_RESUME)

    optimized = OptimizedResume(
        contact=profile.contact,
        summary="Increased performance by 500% and saved $2M for the company.",  # fabricated
        skills=profile.skills[:3],
        experience=[],
        projects=[],
        education=profile.education,
        certifications=[],
        achievements=[],
    )

    report = verify_resume(profile, optimized)
    assert report.errors > 0 or report.warnings > 0
