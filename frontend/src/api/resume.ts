import { apiClient } from './client'
import type { ResumeRecord, OptimizationSession } from '../types'

// ─── Resume Upload & Parsing ─────────────────────────────────────────────────

export async function uploadResume(file: File): Promise<ResumeRecord> {
  const formData = new FormData()
  formData.append('file', file)
  const { data } = await apiClient.post<ResumeRecord>('/api/resumes/upload', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
  return data
}

export async function parseResume(resumeId: string) {
  const { data } = await apiClient.post(`/api/resumes/${resumeId}/parse`)
  return data
}

export async function getResume(resumeId: string) {
  const { data } = await apiClient.get(`/api/resumes/${resumeId}`)
  return data
}

export async function listResumes(): Promise<ResumeRecord[]> {
  const { data } = await apiClient.get<ResumeRecord[]>('/api/resumes/')
  return data
}

// ─── Optimization ────────────────────────────────────────────────────────────

export async function startOptimization(
  resumeId: string,
  jobDescription: string,
  jobTitle?: string,
): Promise<OptimizationSession> {
  const { data } = await apiClient.post<OptimizationSession>('/api/resumes/optimize', {
    resume_id: resumeId,
    job_description: jobDescription,
    job_title: jobTitle,
  })
  return data
}

export async function getOptimizationResult(sessionId: string): Promise<OptimizationSession> {
  const { data } = await apiClient.get<OptimizationSession>(
    `/api/resumes/sessions/${sessionId}`,
  )
  return data
}

export async function listSessions(resumeId: string): Promise<OptimizationSession[]> {
  const { data } = await apiClient.get<OptimizationSession[]>(
    `/api/resumes/${resumeId}/sessions`,
  )
  return data
}

// ─── Editing ─────────────────────────────────────────────────────────────────

export async function applyEdits(sessionId: string, edits: Record<string, unknown>) {
  const { data } = await apiClient.put(`/api/resumes/sessions/${sessionId}/edit`, {
    session_id: sessionId,
    edits,
  })
  return data
}

// ─── Interview Questions ──────────────────────────────────────────────────────

export async function getInterviewQuestions(sessionId: string) {
  const { data } = await apiClient.get(
    `/api/resumes/sessions/${sessionId}/interview-questions`,
  )
  return data
}

// ─── URL Import ──────────────────────────────────────────────────────────────

export async function importResumeFromUrl(url: string): Promise<ResumeRecord> {
  const { data } = await apiClient.post<ResumeRecord>('/api/resumes/import-url', { url })
  return data
}

// ─── Download ────────────────────────────────────────────────────────────────

export function getDownloadUrl(sessionId: string, format: 'pdf' | 'docx'): string {
  const base = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8001'
  return `${base}/api/resumes/sessions/${sessionId}/download/${format}`
}
