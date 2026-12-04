from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum


# ─── Candidate Profile (output of Resume Parser) ────────────────────────────

class ContactInfo(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    location: Optional[str] = None
    linkedin: Optional[str] = None
    github: Optional[str] = None
    portfolio: Optional[str] = None


class Education(BaseModel):
    institution: str
    degree: Optional[str] = None
    field_of_study: Optional[str] = None
    location: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    gpa: Optional[str] = None
    achievements: List[str] = []


class WorkExperience(BaseModel):
    company: str
    title: str
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    location: Optional[str] = None
    is_current: bool = False
    bullets: List[str] = []
    technologies: List[str] = []


class Project(BaseModel):
    name: str
    description: Optional[str] = None
    technologies: List[str] = []
    bullets: List[str] = []
    url: Optional[str] = None


class Certification(BaseModel):
    name: str
    issuer: Optional[str] = None
    date: Optional[str] = None
    credential_id: Optional[str] = None


class CandidateProfile(BaseModel):
    contact: ContactInfo = ContactInfo()
    summary: Optional[str] = None
    skills: List[str] = []
    education: List[Education] = []
    experience: List[WorkExperience] = []
    projects: List[Project] = []
    certifications: List[Certification] = []
    achievements: List[str] = []
    languages: List[str] = []


# ─── JD Analysis ────────────────────────────────────────────────────────────

class JDAnalysis(BaseModel):
    job_title: Optional[str] = None
    company: Optional[str] = None
    required_skills: List[str] = []
    preferred_skills: List[str] = []
    responsibilities: List[str] = []
    qualifications: List[str] = []
    keywords: List[str] = []
    experience_level: Optional[str] = None  # entry / mid / senior
    education_requirement: Optional[str] = None


# ─── Matching Engine ─────────────────────────────────────────────────────────

class SkillMatch(BaseModel):
    skill: str
    matched: bool
    similarity_score: float
    matched_to: Optional[str] = None  # what candidate skill it matched


class MatchResults(BaseModel):
    overall_score: float  # 0-100
    skill_match_score: float
    experience_match_score: float
    education_match_score: float
    keyword_coverage: float
    matched_skills: List[SkillMatch] = []
    missing_skills: List[str] = []
    matching_experience: List[str] = []


# ─── Optimization ────────────────────────────────────────────────────────────

class BulletChange(BaseModel):
    original: str
    optimized: str
    change_type: str  # rewritten | reordered | unchanged
    evidence: Optional[str] = None  # what in original justifies this


class OptimizedExperience(BaseModel):
    company: str
    title: str
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    location: Optional[str] = None
    is_current: bool = False
    bullets: List[BulletChange] = []


class OptimizedResume(BaseModel):
    contact: ContactInfo
    summary: str
    skills: List[str] = []
    experience: List[OptimizedExperience] = []
    projects: List[Project] = []
    education: List[Education] = []
    certifications: List[Certification] = []
    achievements: List[str] = []


# ─── Integrity Report ────────────────────────────────────────────────────────

class IntegrityViolation(BaseModel):
    section: str
    item: str
    issue: str
    severity: str  # warning | error


class IntegrityReport(BaseModel):
    passed: bool
    violations: List[IntegrityViolation] = []
    warnings: int = 0
    errors: int = 0


# ─── API Request / Response Schemas ─────────────────────────────────────────

class ResumeUploadResponse(BaseModel):
    id: str
    filename: str
    file_type: str
    status: str
    created_at: datetime

    class Config:
        from_attributes = True


class OptimizationRequest(BaseModel):
    resume_id: str
    job_description: str
    job_title: Optional[str] = None


class OptimizationStatusResponse(BaseModel):
    id: str
    resume_id: str
    status: str
    overall_match_score: Optional[float] = None
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class OptimizationResultResponse(BaseModel):
    id: str
    resume_id: str
    status: str
    error_message: Optional[str] = None
    jd_analysis: Optional[JDAnalysis] = None
    match_results: Optional[MatchResults] = None
    skill_gaps: Optional[List[str]] = None
    optimized_resume: Optional[OptimizedResume] = None
    integrity_report: Optional[IntegrityReport] = None
    overall_match_score: Optional[float] = None

    class Config:
        from_attributes = True


class ResumeEditRequest(BaseModel):
    session_id: str
    edits: Dict[str, Any]  # section -> changes


class InterviewQuestionsResponse(BaseModel):
    behavioral: List[str] = []
    technical: List[str] = []
    situational: List[str] = []
