import { Check } from 'lucide-react'
import clsx from 'clsx'
import type { PipelineStep } from '../types'

const STEPS: { id: PipelineStep; label: string }[] = [
  { id: 'upload', label: 'Upload' },
  { id: 'jd', label: 'Job Description' },
  { id: 'analysis', label: 'Analysis' },
  { id: 'editor', label: 'Editor' },
  { id: 'export', label: 'Export' },
]

const STEP_ORDER: PipelineStep[] = ['upload', 'jd', 'analysis', 'editor', 'export']

function stepIndex(step: PipelineStep) {
  return STEP_ORDER.indexOf(step)
}

interface PipelineStepsProps {
  current: PipelineStep
}

export default function PipelineSteps({ current }: PipelineStepsProps) {
  const currentIndex = stepIndex(current)

  return (
    <nav className="flex items-center justify-center gap-0 mb-10">
      {STEPS.map((step, i) => {
        const done = i < currentIndex
        const active = i === currentIndex

        return (
          <div key={step.id} className="flex items-center">
            {/* Step bubble */}
            <div className="flex flex-col items-center gap-1.5">
              <div
                className={clsx(
                  'w-8 h-8 rounded-full flex items-center justify-center text-sm font-semibold transition-colors',
                  done && 'bg-green-600 text-white',
                  active && 'bg-brand-600 text-white ring-4 ring-brand-900',
                  !done && !active && 'bg-gray-800 text-gray-500',
                )}
              >
                {done ? <Check className="w-4 h-4" /> : i + 1}
              </div>
              <span
                className={clsx(
                  'text-xs whitespace-nowrap',
                  active ? 'text-brand-400 font-medium' : 'text-gray-600',
                  done && 'text-gray-500',
                )}
              >
                {step.label}
              </span>
            </div>

            {/* Connector line */}
            {i < STEPS.length - 1 && (
              <div
                className={clsx(
                  'w-16 h-0.5 mb-5 mx-1',
                  i < currentIndex ? 'bg-green-600' : 'bg-gray-800',
                )}
              />
            )}
          </div>
        )
      })}
    </nav>
  )
}
