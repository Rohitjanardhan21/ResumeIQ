import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import toast from 'react-hot-toast'
import { ArrowRight, Clock, FileText, Zap, Link, Upload, Trash2 } from 'lucide-react'
import { uploadResume, parseResume, listResumes, deleteResume, startOptimization, importResumeFromUrl } from '../api/resume'
import { getWorkspaceToken, setWorkspaceToken } from '../api/client'
import { useAppStore } from '../store/appStore'
import UploadZone from '../components/UploadZone'
import PipelineSteps from '../components/PipelineSteps'
import StatusBadge from '../components/StatusBadge'
import ProgressPipeline from '../components/ProgressPipeline'

type UploadMode = 'file' | 'url'

export default function Dashboard() {
  const qc = useQueryClient()
  const {
    currentStep, setCurrentStep,
    currentResume, setCurrentResume,
    jobDescription, setJobDescription,
    jobTitle, setJobTitle,
    isProcessing, processingStatus, setProcessing,
    reset,
  } = useAppStore()

  const [optimizingSessionId, setOptimizingSessionId] = useState<string | null>(null)
  const [uploadMode, setUploadMode] = useState<UploadMode>('file')
  const [resumeUrl, setResumeUrl] = useState('')
  const [recoveryKey, setRecoveryKey] = useState('')
  const [showRecoveryInput, setShowRecoveryInput] = useState(false)

  // ── Fetch previous resumes ──────────────────────────────────────────────
  const { data: resumes = [] } = useQuery({
    queryKey: ['resumes'],
    queryFn: listResumes,
  })

  // ── Upload mutation ──────────────────────────────────────────────────────
  const uploadMut = useMutation({
    mutationFn: async (file: File) => {
      setProcessing(true, 'Uploading resume…')
      const record = await uploadResume(file)
      setCurrentResume(record)
      setProcessing(true, 'Extracting content…')
      await parseResume(record.id)
      return record
    },
    onSuccess: (record) => {
      setProcessing(false)
      setCurrentResume(record)
      setCurrentStep('jd')
      qc.invalidateQueries({ queryKey: ['resumes'] })
      toast.success('Resume uploaded and parsed!')
    },
    onError: () => setProcessing(false),
  })

  // ── URL import mutation ──────────────────────────────────────────────────
  const urlMut = useMutation({
    mutationFn: async (url: string) => {
      setProcessing(true, 'Fetching resume from URL…')
      const record = await importResumeFromUrl(url)
      setCurrentResume(record)
      setProcessing(true, 'Extracting content…')
      await parseResume(record.id)
      return record
    },
    onSuccess: (record) => {
      setProcessing(false)
      setCurrentResume(record)
      setCurrentStep('jd')
      qc.invalidateQueries({ queryKey: ['resumes'] })
      toast.success('Resume imported and parsed!')
    },
    onError: () => setProcessing(false),
  })

  const deleteMut = useMutation({
    mutationFn: deleteResume,
    onSuccess: (_, resumeId) => {
      if (currentResume?.id === resumeId) {
        setCurrentResume(null)
        setCurrentStep('upload')
      }
      qc.invalidateQueries({ queryKey: ['resumes'] })
      toast.success('Resume and all linked data deleted.')
    },
  })

  // ── Optimize mutation ────────────────────────────────────────────────────
  const optimizeMut = useMutation({
    mutationFn: async () => {
      if (!currentResume) throw new Error('No resume selected')
      const session = await startOptimization(currentResume.id, jobDescription, jobTitle || undefined)
      return session
    },
    onSuccess: (session) => {
      setCurrentStep('analysis')
      setOptimizingSessionId(session.id)
      toast.success('Pipeline started!')
    },
    onError: () => setProcessing(false),
  })

  const canOptimize = currentResume && jobDescription.trim().length > 50
  const isUrlValid = resumeUrl.trim().startsWith('http') && (
    resumeUrl.includes('.pdf') || resumeUrl.includes('.docx')
  )

  // ── Show progress view while optimizing ─────────────────────────────────
  if (optimizingSessionId) {
    return (
      <div>
        <div className="text-center mb-10">
          <h1 className="text-4xl font-bold text-white mb-3">
            Resume<span className="text-brand-400">IQ</span>
          </h1>
        </div>
        <PipelineSteps current={currentStep} />
        <ProgressPipeline sessionId={optimizingSessionId} />
      </div>
    )
  }

  return (
    <div>
      {/* Header */}
      <div className="text-center mb-10">
        <h1 className="text-4xl font-bold text-white mb-3">
          Resume<span className="text-brand-400">IQ</span>
        </h1>
        <p className="text-gray-400 max-w-xl mx-auto">
          Transform your resume into a job-specific, ATS-optimized document —
          backed by real AI, with zero fabrication.
        </p>
        <p className="text-xs text-gray-600 mt-3">
          Your private workspace is saved in this browser.{' '}
          <button
            type="button"
            className="text-brand-400 hover:text-brand-300 underline"
            onClick={async () => {
              try {
                await navigator.clipboard.writeText(getWorkspaceToken())
                toast.success('Workspace recovery key copied.')
              } catch {
                toast.error('Could not access clipboard. Check browser permissions.')
              }
            }}
          >
            Copy recovery key
          </button>
          {' '}to use it on another device or browser.
        </p>
        <button
          type="button"
          className="text-xs text-gray-500 hover:text-gray-300 mt-2 underline"
          onClick={() => setShowRecoveryInput((visible) => !visible)}
        >
          {showRecoveryInput ? 'Cancel workspace restore' : 'Restore a workspace'}
        </button>
        {showRecoveryInput && (
          <form
            className="flex flex-col sm:flex-row gap-2 max-w-xl mx-auto mt-3"
            onSubmit={(event) => {
              event.preventDefault()
              try {
                setWorkspaceToken(recoveryKey)
                qc.clear()
                reset()
                setRecoveryKey('')
                setShowRecoveryInput(false)
                toast.success('Workspace restored.')
              } catch (error) {
                toast.error(error instanceof Error ? error.message : 'Could not restore workspace.')
              }
            }}
          >
            <input
              type="password"
              autoComplete="off"
              aria-label="Workspace recovery key"
              placeholder="Paste your workspace recovery key"
              className="input flex-1"
              value={recoveryKey}
              onChange={(event) => setRecoveryKey(event.target.value)}
            />
            <button type="submit" className="btn-secondary" disabled={!recoveryKey.trim()}>
              Restore
            </button>
          </form>
        )}
      </div>

      <PipelineSteps current={currentStep} />

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-10">

        {/* ── Step 1: Resume Input ───────────────────────────────────────── */}
        <div className="card">
          <div className="flex items-center gap-2 mb-4">
            <span className="w-6 h-6 bg-brand-700 rounded-full flex items-center justify-center text-xs font-bold text-white">1</span>
            <h2 className="font-semibold text-white">Your Resume</h2>
          </div>

          {/* Mode toggle */}
          <div className="flex gap-1 p-1 bg-gray-800 rounded-lg mb-4">
            <button
              onClick={() => setUploadMode('file')}
              className={`flex-1 flex items-center justify-center gap-2 py-2 rounded-md text-sm font-medium transition-colors ${
                uploadMode === 'file'
                  ? 'bg-brand-600 text-white'
                  : 'text-gray-400 hover:text-white'
              }`}
            >
              <Upload className="w-4 h-4" />
              Upload File
            </button>
            <button
              onClick={() => setUploadMode('url')}
              className={`flex-1 flex items-center justify-center gap-2 py-2 rounded-md text-sm font-medium transition-colors ${
                uploadMode === 'url'
                  ? 'bg-brand-600 text-white'
                  : 'text-gray-400 hover:text-white'
              }`}
            >
              <Link className="w-4 h-4" />
              Import from URL
            </button>
          </div>

          {/* File upload */}
          {uploadMode === 'file' && (
            <UploadZone
              onUpload={(file) => uploadMut.mutate(file)}
              isLoading={uploadMut.isPending || (isProcessing && uploadMode === 'file')}
            />
          )}

          {/* URL import */}
          {uploadMode === 'url' && (
            <div className="space-y-3">
              <div>
                <input
                  type="url"
                  className="input"
                  placeholder="https://example.com/my-resume.pdf"
                  value={resumeUrl}
                  onChange={(e) => setResumeUrl(e.target.value)}
                />
                <p className="text-xs text-gray-600 mt-1">
                  Must be a direct link to a .pdf or .docx file
                </p>
              </div>
              <button
                onClick={() => urlMut.mutate(resumeUrl)}
                disabled={!isUrlValid || urlMut.isPending || isProcessing}
                className="btn-primary w-full flex items-center justify-center gap-2"
              >
                {urlMut.isPending || (isProcessing && uploadMode === 'url') ? (
                  <>
                    <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" />
                    {processingStatus || 'Importing…'}
                  </>
                ) : (
                  <>
                    <Link className="w-4 h-4" />
                    Import Resume
                  </>
                )}
              </button>
              <div className="text-xs text-gray-600 space-y-1 pt-1">
                <p className="font-medium text-gray-500">Works with:</p>
                <p>• Direct PDF/DOCX links from Google Drive, Dropbox, OneDrive</p>
                <p>• GitHub raw file links</p>
                <p>• Any publicly accessible file URL</p>
              </div>
            </div>
          )}

          {/* Selected resume indicator */}
          {currentResume && (
            <div className="mt-4 flex items-center justify-between p-3 bg-gray-800 rounded-lg">
              <div className="flex items-center gap-2 min-w-0">
                <FileText className="w-4 h-4 text-brand-400 flex-shrink-0" />
                <span className="text-sm text-white truncate max-w-[200px]">
                  {currentResume.filename}
                </span>
              </div>
              <StatusBadge status={currentResume.status} />
            </div>
          )}
        </div>

        {/* ── Step 2: Job Description ────────────────────────────────────── */}
        <div className="card">
          <div className="flex items-center gap-2 mb-4">
            <span className="w-6 h-6 bg-brand-700 rounded-full flex items-center justify-center text-xs font-bold text-white">2</span>
            <h2 className="font-semibold text-white">Job Description</h2>
          </div>

          <div className="space-y-3">
            <input
              type="text"
              className="input"
              placeholder="Job title (e.g. Senior Software Engineer)"
              value={jobTitle}
              onChange={(e) => setJobTitle(e.target.value)}
            />
            <textarea
              className="input resize-none"
              rows={9}
              placeholder="Paste the full job description here…"
              value={jobDescription}
              onChange={(e) => setJobDescription(e.target.value)}
            />
            <p className="text-xs text-gray-600">
              {jobDescription.length} characters
              {jobDescription.length < 50 && jobDescription.length > 0 && (
                <span className="text-yellow-500 ml-2">Paste more of the JD for better results</span>
              )}
            </p>
          </div>
        </div>
      </div>

      {/* ── Optimize CTA ─────────────────────────────────────────────────── */}
      <div className="flex flex-col items-center gap-4">
        <button
          onClick={() => optimizeMut.mutate()}
          disabled={!canOptimize || optimizeMut.isPending || isProcessing}
          className="btn-primary flex items-center gap-2 text-base px-8 py-3"
        >
          <Zap className="w-5 h-5" />
          Optimize Resume
          <ArrowRight className="w-4 h-4" />
        </button>
        {!currentResume && (
          <p className="text-sm text-gray-600">Upload or import a resume to get started</p>
        )}
        {currentResume && !canOptimize && (
          <p className="text-sm text-gray-600">Paste a job description to continue</p>
        )}
      </div>

      {/* ── Previous Resumes ─────────────────────────────────────────────── */}
      {resumes.length > 0 && (
        <div className="mt-12">
          <h3 className="section-title">Previous Uploads</h3>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
            {resumes.map((r) => (
              <div
                key={r.id}
                className="card cursor-pointer hover:border-gray-700 transition-colors flex items-center justify-between"
                onClick={() => {
                  setCurrentResume(r)
                  setCurrentStep('jd')
                  toast.success(`Selected: ${r.filename}`)
                }}
              >
                <div className="flex items-center gap-3 min-w-0">
                  <FileText className="w-4 h-4 text-brand-400 flex-shrink-0" />
                  <div className="min-w-0">
                    <p className="text-sm text-white truncate">{r.filename}</p>
                    <p className="text-xs text-gray-600 flex items-center gap-1 mt-0.5">
                      <Clock className="w-3 h-3" />
                      {new Date(r.created_at).toLocaleDateString()}
                    </p>
                  </div>
                </div>
                <div className="flex items-center gap-3">
                  <StatusBadge status={r.status} />
                  <button
                    type="button"
                    aria-label={`Delete ${r.filename} and all related data`}
                    title="Delete resume and all related data"
                    disabled={deleteMut.isPending}
                    className="text-gray-500 hover:text-red-400 disabled:opacity-50"
                    onClick={(event) => {
                      event.stopPropagation()
                      if (window.confirm(
                        `Permanently delete "${r.filename}" and all its parsed data, analyses, and exports?`,
                      )) {
                        deleteMut.mutate(r.id)
                      }
                    }}
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
