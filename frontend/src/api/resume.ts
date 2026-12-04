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

export async function deleteResume(resumeId: string): Promise<void> {
  await apiClient.delete(`/api/resumes/${resumeId}`)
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

export async function downloadResume(
  sessionId: string,
  format: 'pdf' | 'docx',
  template = 'jake',
): Promise<void> {
  const { data } = await apiClient.get<Blob>(
    `/api/resumes/sessions/${sessionId}/download/${format}`,
    {
      responseType: 'blob',
      params: format === 'pdf' ? { template } : undefined,
    },
  )
  const url = URL.createObjectURL(data)
  const link = document.createElement('a')
  link.href = url
  link.download = format === 'pdf' ? `resume_${template}.pdf` : 'resume.docx'
  document.body.appendChild(link)
  link.click()
  link.remove()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}
