// ─── API Types (mirrors backend Pydantic schemas) ───────────────────────────

export interface ContactInfo {
  name?: string
  email?: string
  phone?: string
  location?: string
  linkedin?: string
  github?: string
  portfolio?: string
}

export interface Education {
  institution: string
  degree?: string
  field_of_study?: string
  start_date?: string
  end_date?: string
  gpa?: string
  achievements: string[]
}

export interface WorkExperience {
  company: string
  title: string
  start_date?: string
  end_date?: string
  location?: string
  is_current: boolean
  bullets: string[]
  technologies: string[]
}

export interface Project {
  name: string
  description?: string
  technologies: string[]
  bullets: string[]
  url?: string
}

export interface Certification {
  name: string
  issuer?: string
  date?: string
  credential_id?: string
}

export interface CandidateProfile {
  contact: ContactInfo
  summary?: string
  skills: string[]
  education: Education[]
  experience: WorkExperience[]
  projects: Project[]
  certifications: Certification[]
  achievements: string[]
  languages: string[]
}

export interface JDAnalysis {
  job_title?: string
  company?: string
  required_skills: string[]
  preferred_skills: string[]
  responsibilities: string[]
  qualifications: string[]
  keywords: string[]
  experience_level?: string
  education_requirement?: string
}

export interface SkillMatch {
  skill: string
  matched: boolean
  similarity_score: number
  matched_to?: string
}

export interface MatchResults {
  overall_score: number
  skill_match_score: number
  experience_match_score: number
  education_match_score: number
  keyword_coverage: number
  matched_skills: SkillMatch[]
  missing_skills: string[]
  matching_experience: string[]
}

export interface BulletChange {
  original: string
  optimized: string
  change_type: 'rewritten' | 'reordered' | 'unchanged'
  evidence?: string
}

export interface OptimizedExperience {
  company: string
  title: string
  start_date?: string
  end_date?: string
  location?: string
  is_current: boolean
  bullets: BulletChange[]
}

export interface OptimizedResume {
  contact: ContactInfo
  summary: string
  skills: string[]
  experience: OptimizedExperience[]
  projects: Project[]
  education: Education[]
  certifications: Certification[]
  achievements: string[]
}

export interface IntegrityViolation {
  section: string
  item: string
  issue: string
  severity: 'warning' | 'error'
}

export interface IntegrityReport {
  passed: boolean
  violations: IntegrityViolation[]
  warnings: number
  errors: number
}

export interface SkillGapReport {
  critical_gaps: string[]
  recommended_improvements: string[]
  transferable_skills: string[]
  match_percentage: number
  summary: string
}

// ─── UI-level types ──────────────────────────────────────────────────────────

export interface ResumeRecord {
  id: string
  filename: string
  file_type: string
  status: 'uploaded' | 'parsing' | 'parsed' | 'error'
  created_at: string
}

export interface OptimizationSession {
  id: string
  resume_id: string
  status: 'pending' | 'analyzing' | 'matching' | 'optimizing' | 'verifying' | 'completed' | 'error'
  error_message?: string
  overall_match_score?: number
  created_at: string
  updated_at?: string
  jd_analysis?: JDAnalysis
  match_results?: MatchResults
  skill_gaps?: string[]
  optimized_resume?: OptimizedResume
  integrity_report?: IntegrityReport
}

export type PipelineStep =
  | 'upload'
  | 'jd'
  | 'analysis'
  | 'editor'
  | 'export'
