import { create } from 'zustand'
import { devtools } from 'zustand/middleware'
import type { ResumeRecord, OptimizationSession, PipelineStep } from '../types'

interface AppState {
  // Current pipeline step
  currentStep: PipelineStep
  setCurrentStep: (step: PipelineStep) => void

  // Uploaded resume
  currentResume: ResumeRecord | null
  setCurrentResume: (resume: ResumeRecord | null) => void

  // Job description input
  jobDescription: string
  jobTitle: string
  setJobDescription: (jd: string) => void
  setJobTitle: (title: string) => void

  // Active optimization session
  currentSession: OptimizationSession | null
  setCurrentSession: (session: OptimizationSession | null) => void

  // Loading / status
  isProcessing: boolean
  processingStatus: string
  setProcessing: (loading: boolean, status?: string) => void

  // Reset
  reset: () => void
}

export const useAppStore = create<AppState>()(
  devtools(
    (set) => ({
      currentStep: 'upload',
      setCurrentStep: (step) => set({ currentStep: step }),

      currentResume: null,
      setCurrentResume: (resume) => set({ currentResume: resume }),

      jobDescription: '',
      jobTitle: '',
      setJobDescription: (jd) => set({ jobDescription: jd }),
      setJobTitle: (title) => set({ jobTitle: title }),

      currentSession: null,
      setCurrentSession: (session) => set({ currentSession: session }),

      isProcessing: false,
      processingStatus: '',
      setProcessing: (loading, status = '') =>
        set({ isProcessing: loading, processingStatus: status }),

      reset: () =>
        set({
          currentStep: 'upload',
          currentResume: null,
          currentSession: null,
          jobDescription: '',
          jobTitle: '',
          isProcessing: false,
          processingStatus: '',
        }),
    }),
    { name: 'ResumeIQ' },
  ),
)
