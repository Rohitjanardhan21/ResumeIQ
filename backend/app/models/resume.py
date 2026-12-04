from sqlalchemy import Column, String, Text, DateTime, Float, JSON, ForeignKey, Integer, Enum, LargeBinary
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import enum
import uuid

from app.core.database import Base


def generate_uuid():
    return str(uuid.uuid4())


class ResumeStatus(str, enum.Enum):
    UPLOADED = "uploaded"
    PARSING = "parsing"
    PARSED = "parsed"
    ERROR = "error"


class OptimizationStatus(str, enum.Enum):
    PENDING = "pending"
    ANALYZING = "analyzing"
    MATCHING = "matching"
    OPTIMIZING = "optimizing"
    VERIFYING = "verifying"
    COMPLETED = "completed"
    ERROR = "error"


class Resume(Base):
    __tablename__ = "resumes"

    id = Column(String, primary_key=True, default=generate_uuid)
    owner_id = Column(String(64), nullable=True, index=True)
    filename = Column(String, nullable=False)
    file_path = Column(String, nullable=False)
    file_type = Column(String, nullable=False)  # pdf | docx
    file_content = Column(LargeBinary, nullable=True)
    raw_text = Column(Text, nullable=True)
    status = Column(Enum(ResumeStatus), default=ResumeStatus.UPLOADED)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Parsed structured data
    parsed_data = Column(JSON, nullable=True)  # CandidateProfile as JSON

    # Relationships
    optimizations = relationship("OptimizationSession", back_populates="resume", cascade="all, delete-orphan")


class OptimizationSession(Base):
    __tablename__ = "optimization_sessions"

    id = Column(String, primary_key=True, default=generate_uuid)
    resume_id = Column(String, ForeignKey("resumes.id"), nullable=False)
    job_title = Column(String, nullable=True)
    job_description = Column(Text, nullable=False)
    status = Column(Enum(OptimizationStatus), default=OptimizationStatus.PENDING)
    error_message = Column(Text, nullable=True)
    overall_match_score = Column(Float, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Analysis results stored as JSON
    jd_analysis = Column(JSON, nullable=True)
    match_results = Column(JSON, nullable=True)
    skill_gaps = Column(JSON, nullable=True)
    optimized_resume = Column(JSON, nullable=True)   # OptimizedResume as JSON
    integrity_report = Column(JSON, nullable=True)

    # Tracking user edits
    user_edits = Column(JSON, nullable=True)
    final_resume = Column(JSON, nullable=True)

    # Output files
    output_pdf_path = Column(String, nullable=True)
    output_docx_path = Column(String, nullable=True)
    output_docx_content = Column(LargeBinary, nullable=True)

    # Relationships
    resume = relationship("Resume", back_populates="optimizations")
