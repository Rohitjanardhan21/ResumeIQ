import { useState } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import toast from 'react-hot-toast'
import { ArrowRight, CheckCheck, RotateCcw, Eye, EyeOff } from 'lucide-react'
import { getOptimizationResult, applyEdits } from '../api/resume'
import PipelineSteps from '../components/PipelineSteps'
import { useAppStore } from '../store/appStore'
import type { BulletChange } from '../types'

export default function EditorPage() {
  const { sessionId } = useParams<{ sessionId: string }>()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const { setCurrentStep } = useAppStore()
  const [acceptedBullets, setAcceptedBullets] = useState<Record<string, boolean>>({})
  const [showDiff, setShowDiff] = useState(true)

  const { data: session, isLoading } = useQuery({
    queryKey: ['session', sessionId],
    queryFn: () => getOptimizationResult(sessionId!),
    enabled: !!sessionId,
  })

  const editMut = useMutation({
    mutationFn: (edits: Record<string, unknown>) => applyEdits(sessionId!, edits),
    onSuccess: async () => {
      toast.success('Changes saved!')
      await queryClient.invalidateQueries({ queryKey: ['session', sessionId] })
      setCurrentStep('export')
      navigate(`/export/${sessionId}`)
    },
  })

  if (isLoading) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[400px] gap-4">
        <div className="w-10 h-10 border-4 border-brand-600 border-t-transparent rounded-full animate-spin" />
        <p className="text-gray-400">Loading editor…</p>
      </div>
    )
  }

  const optimized = session?.optimized_resume
  if (!optimized) return <p className="text-center text-gray-500">No optimization data found.</p>

  const totalBullets = optimized.experience.reduce(
    (acc, job) => acc + job.bullets.length, 0
  )
  const acceptedCount = Object.values(acceptedBullets).filter(Boolean).length

  const handleAcceptAll = () => {
    const all: Record<string, boolean> = {}
    optimized.experience.forEach((job, ji) => {
      job.bullets.forEach((_, bi) => {
        all[`${ji}-${bi}`] = true
      })
    })
    setAcceptedBullets(all)
  }

  const handleRejectAll = () => setAcceptedBullets({})

  const handleSave = () => {
    // Build final experience with accepted/rejected bullets
    const finalExperience = optimized.experience.map((job, ji) => ({
      ...job,
      bullets: job.bullets.map((bullet: BulletChange, bi: number) => {
        const key = `${ji}-${bi}`
        return acceptedBullets[key] ? bullet.optimized : bullet.original
      }),
    }))
    editMut.mutate({ experience: finalExperience })
  }

  return (
    <div>
      <PipelineSteps current="editor" />

      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-white mb-1">Resume Editor</h1>
          <p className="text-gray-400 text-sm">
            {acceptedCount} of {totalBullets} changes accepted
          </p>
        </div>
        <div className="flex items-center gap-3">
          <button
            onClick={() => setShowDiff((v) => !v)}
            className="btn-ghost flex items-center gap-2 text-sm"
          >
            {showDiff ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
            {showDiff ? 'Hide diff' : 'Show diff'}
          </button>
          <button onClick={handleRejectAll} className="btn-secondary flex items-center gap-2 text-sm">
            <RotateCcw className="w-4 h-4" />
            Reject All
          </button>
          <button onClick={handleAcceptAll} className="btn-primary flex items-center gap-2 text-sm">
            <CheckCheck className="w-4 h-4" />
            Accept All
          </button>
        </div>
      </div>

      {/* ── Summary ──────────────────────────────────────────────────────── */}
      <div className="card mb-6">
        <h3 className="section-title">Professional Summary</h3>
        <p className="text-gray-200 text-sm leading-relaxed">{optimized.summary}</p>
      </div>

      {/* ── Skills ───────────────────────────────────────────────────────── */}
      <div className="card mb-6">
        <h3 className="section-title">Skills (JD-prioritized)</h3>
        <div className="flex flex-wrap gap-2">
          {optimized.skills.map((skill) => (
            <span key={skill} className="badge badge-blue">{skill}</span>
          ))}
        </div>
      </div>

      {/* ── Experience Bullets ───────────────────────────────────────────── */}
      {optimized.experience.map((job, ji) => (
        <div key={ji} className="card mb-6">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="text-white font-semibold">{job.title}</h3>
              <p className="text-gray-400 text-sm">{job.company}</p>
            </div>
            <span className="text-xs text-gray-600">
              {job.start_date} {job.end_date ? `– ${job.end_date}` : job.is_current ? '– Present' : ''}
            </span>
          </div>

          <div className="space-y-3">
            {job.bullets.map((bullet: BulletChange, bi: number) => {
              const key = `${ji}-${bi}`
              const accepted = acceptedBullets[key] ?? false
              const changed = bullet.change_type !== 'unchanged'

              return (
                <div
                  key={bi}
                  className={`rounded-lg border p-3 transition-colors ${
                    !changed
                      ? 'border-gray-800 bg-gray-900/50'
                      : accepted
                      ? 'border-green-800 bg-green-900/10'
                      : 'border-gray-700 bg-gray-900'
                  }`}
                >
                  {changed && showDiff ? (
                    <div className="space-y-2">
                      {/* Original */}
                      <div className="flex items-start gap-2">
                        <span className="text-xs font-mono text-red-400 mt-0.5 w-4 flex-shrink-0">−</span>
                        <p className="text-sm text-red-300 line-through leading-relaxed">
                          {bullet.original}
                        </p>
                      </div>
                      {/* Optimized */}
                      <div className="flex items-start gap-2">
                        <span className="text-xs font-mono text-green-400 mt-0.5 w-4 flex-shrink-0">+</span>
                        <p className="text-sm text-green-300 leading-relaxed">
                          {bullet.optimized}
                        </p>
                      </div>
                    </div>
                  ) : (
                    <p className="text-sm text-gray-300 leading-relaxed">
                      • {accepted ? bullet.optimized : bullet.original}
                    </p>
                  )}

                  {changed && (
                    <div className="flex items-center gap-2 mt-3 pt-3 border-t border-gray-800">
                      <button
                        onClick={() => setAcceptedBullets((prev) => ({ ...prev, [key]: true }))}
                        className={`text-xs px-3 py-1 rounded-md transition-colors ${
                          accepted
                            ? 'bg-green-700 text-white'
                            : 'bg-gray-800 text-gray-400 hover:bg-green-900 hover:text-green-300'
                        }`}
                      >
                        Accept
                      </button>
                      <button
                        onClick={() => setAcceptedBullets((prev) => ({ ...prev, [key]: false }))}
                        className={`text-xs px-3 py-1 rounded-md transition-colors ${
                          !accepted
                            ? 'bg-gray-700 text-white'
                            : 'bg-gray-800 text-gray-400 hover:bg-red-900 hover:text-red-300'
                        }`}
                      >
                        Keep Original
                      </button>
                      <span className="text-xs text-gray-600 ml-auto">{bullet.change_type}</span>
                    </div>
                  )}
                </div>
              )
            })}
          </div>
        </div>
      ))}

      {/* ── Save & Continue ──────────────────────────────────────────────── */}
      <div className="flex justify-center mt-6">
        <button
          onClick={handleSave}
          disabled={editMut.isPending}
          className="btn-primary flex items-center gap-2 text-base px-8 py-3"
        >
          {editMut.isPending ? (
            <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" />
          ) : (
            <ArrowRight className="w-4 h-4" />
          )}
          Save & Export
        </button>
      </div>
    </div>
  )
}
