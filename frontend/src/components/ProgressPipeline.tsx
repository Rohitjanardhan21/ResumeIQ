import { useEffect, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import { CheckCircle, Circle, Loader2 } from 'lucide-react'
import { getOptimizationResult } from '../api/resume'

const STEPS = [
  { status: 'analyzing',  label: 'Analyzing job description',       detail: 'Extracting required skills, responsibilities and keywords' },
  { status: 'matching',   label: 'Matching your profile',           detail: 'Running semantic similarity against your experience' },
  { status: 'optimizing', label: 'Optimizing resume content',       detail: 'Rewriting bullets using local LLM — this is the slow part' },
  { status: 'verifying',  label: 'Verifying integrity',             detail: 'Checking every claim against your original resume' },
  { status: 'completed',  label: 'Generating documents',            detail: 'Producing PDF and DOCX files' },
]

const STATUS_ORDER = ['pending', 'analyzing', 'matching', 'optimizing', 'verifying', 'completed', 'error']

function stepIndex(status: string) {
  return STATUS_ORDER.indexOf(status)
}

interface Props {
  sessionId: string
}

export default function ProgressPipeline({ sessionId }: Props) {
  const navigate = useNavigate()
  const [elapsed, setElapsed] = useState(0)

  // Poll every 2 seconds until completed or error
  const { data: session } = useQuery({
    queryKey: ['session', sessionId],
    queryFn: () => getOptimizationResult(sessionId),
    refetchInterval: (query) => {
      const status = query.state.data?.status
      if (status === 'completed' || status === 'error') return false
      return 2000
    },
  })

  // Elapsed timer
  useEffect(() => {
    const t = setInterval(() => setElapsed((e) => e + 1), 1000)
    return () => clearInterval(t)
  }, [])

  // Navigate when done
  useEffect(() => {
    if (session?.status === 'completed') {
      setTimeout(() => navigate(`/analysis/${sessionId}`), 800)
    }
  }, [session?.status, sessionId, navigate])

  const currentStatus = session?.status || 'pending'
  const currentIndex = stepIndex(currentStatus)
  const isError = currentStatus === 'error'

  return (
    <div className="max-w-lg mx-auto">
      <div className="card">
        <div className="flex items-center justify-between mb-6">
          <h2 className="text-lg font-semibold text-white">Optimizing your resume</h2>
          <span className="text-sm text-gray-500 font-mono">{elapsed}s</span>
        </div>

        {/* Steps */}
        <div className="space-y-4">
          {STEPS.map((step, i) => {
            const stepStatusIndex = stepIndex(step.status)
            const done = currentIndex > stepStatusIndex
            const active = currentIndex === stepStatusIndex
            const pending = currentIndex < stepStatusIndex

            return (
              <div key={step.status} className="flex items-start gap-3">
                {/* Icon */}
                <div className="mt-0.5 flex-shrink-0">
                  {done ? (
                    <CheckCircle className="w-5 h-5 text-green-400" />
                  ) : active ? (
                    <Loader2 className="w-5 h-5 text-brand-400 animate-spin" />
                  ) : (
                    <Circle className="w-5 h-5 text-gray-700" />
                  )}
                </div>

                {/* Label */}
                <div>
                  <p className={`text-sm font-medium ${
                    done ? 'text-gray-400 line-through' :
                    active ? 'text-white' :
                    'text-gray-600'
                  }`}>
                    {step.label}
                  </p>
                  {active && (
                    <p className="text-xs text-gray-500 mt-0.5">{step.detail}</p>
                  )}
                </div>
              </div>
            )
          })}
        </div>

        {/* Progress bar */}
        <div className="mt-6 h-1.5 bg-gray-800 rounded-full overflow-hidden">
          <div
            className="h-full bg-brand-500 rounded-full transition-all duration-700"
            style={{ width: `${Math.max(5, (currentIndex / (STATUS_ORDER.length - 2)) * 100)}%` }}
          />
        </div>

        {isError && (
          <div className="mt-4 p-3 bg-red-900/30 border border-red-800 rounded-lg text-red-400 text-sm">
            Something went wrong during optimization. Please try again.
          </div>
        )}

        {currentStatus === 'optimizing' && (
          <p className="text-xs text-gray-600 mt-4 text-center">
            💡 LLM rewriting takes 30–90s on CPU — subsequent runs are faster
          </p>
        )}
      </div>
    </div>
  )
}
