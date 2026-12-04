import { useParams, useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { ArrowRight, CheckCircle, XCircle, AlertTriangle, TrendingUp } from 'lucide-react'
import { getOptimizationResult } from '../api/resume'
import ScoreRing from '../components/ScoreRing'
import PipelineSteps from '../components/PipelineSteps'
import { useAppStore } from '../store/appStore'
import { RadarChart, Radar, PolarGrid, PolarAngleAxis, ResponsiveContainer, Tooltip } from 'recharts'

export default function AnalysisPage() {
  const { sessionId } = useParams<{ sessionId: string }>()
  const navigate = useNavigate()
  const { setCurrentStep } = useAppStore()

  const { data: session, isLoading } = useQuery({
    queryKey: ['session', sessionId],
    queryFn: () => getOptimizationResult(sessionId!),
    enabled: !!sessionId,
  })

  if (isLoading) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[400px] gap-4">
        <div className="w-10 h-10 border-4 border-brand-600 border-t-transparent rounded-full animate-spin" />
        <p className="text-gray-400">Loading analysis…</p>
      </div>
    )
  }

  if (!session) return <p className="text-center text-gray-500">Session not found.</p>

  const match = session.match_results
  const jd = session.jd_analysis
  const gaps = session.skill_gaps || []
  const integrity = session.integrity_report

  const radarData = match
    ? [
        { subject: 'Skills', score: match.skill_match_score },
        { subject: 'Experience', score: match.experience_match_score },
        { subject: 'Education', score: match.education_match_score },
        { subject: 'Keywords', score: match.keyword_coverage },
      ]
    : []

  return (
    <div>
      <PipelineSteps current="analysis" />

      <div className="mb-8">
        <h1 className="text-2xl font-bold text-white mb-1">Resume Analysis</h1>
        {jd?.job_title && (
          <p className="text-gray-400">
            Matching against: <span className="text-brand-400 font-medium">{jd.job_title}</span>
          </p>
        )}
      </div>

      {/* ── Score Overview ──────────────────────────────────────────────────── */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 mb-8">
        {/* Overall score ring */}
        <div className="card flex flex-col items-center justify-center">
          <ScoreRing score={session.overall_match_score ?? 0} size={160} label="Overall Match" />
          <p className="text-xs text-gray-500 mt-3 text-center">
            {(session.overall_match_score ?? 0) >= 75
              ? '✅ Strong match — ready to apply'
              : (session.overall_match_score ?? 0) >= 50
              ? '⚠️ Moderate match — optimization recommended'
              : '❌ Weak match — significant gaps exist'}
          </p>
        </div>

        {/* Radar chart */}
        <div className="card lg:col-span-2">
          <h3 className="section-title">Score Breakdown</h3>
          <ResponsiveContainer width="100%" height={200}>
            <RadarChart data={radarData}>
              <PolarGrid stroke="#374151" />
              <PolarAngleAxis dataKey="subject" tick={{ fill: '#9ca3af', fontSize: 12 }} />
              <Radar
                name="Score"
                dataKey="score"
                stroke="#3b82f6"
                fill="#3b82f6"
                fillOpacity={0.25}
              />
              <Tooltip
                contentStyle={{ background: '#1f2937', border: '1px solid #374151', borderRadius: '8px' }}
                formatter={(v: number) => [`${v.toFixed(1)}%`]}
              />
            </RadarChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-8">
        {/* ── Matched Skills ──────────────────────────────────────────────── */}
        <div className="card">
          <h3 className="section-title">Skill Match</h3>
          <div className="space-y-2 max-h-64 overflow-y-auto">
            {match?.matched_skills.map((sm) => (
              <div key={sm.skill} className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2 min-w-0">
                  {sm.matched ? (
                    <CheckCircle className="w-4 h-4 text-green-400 flex-shrink-0" />
                  ) : (
                    <XCircle className="w-4 h-4 text-red-400 flex-shrink-0" />
                  )}
                  <span className="text-sm text-gray-300 truncate">{sm.skill}</span>
                </div>
                <div className="flex items-center gap-2 flex-shrink-0">
                  {sm.matched_to && (
                    <span className="text-xs text-gray-600">→ {sm.matched_to}</span>
                  )}
                  <span className="text-xs font-mono text-gray-500">
                    {(sm.similarity_score * 100).toFixed(0)}%
                  </span>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* ── Skill Gaps ──────────────────────────────────────────────────── */}
        <div className="card">
          <h3 className="section-title flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 text-yellow-400" />
            Critical Skill Gaps
          </h3>
          {gaps.length === 0 ? (
            <div className="flex items-center gap-2 text-green-400 mt-4">
              <CheckCircle className="w-5 h-5" />
              <span className="text-sm">No critical gaps identified!</span>
            </div>
          ) : (
            <div className="flex flex-wrap gap-2 mt-2">
              {gaps.map((gap) => (
                <span key={gap} className="badge badge-red">{gap}</span>
              ))}
            </div>
          )}

          {jd?.preferred_skills && jd.preferred_skills.length > 0 && (
            <div className="mt-4">
              <p className="text-xs text-gray-600 mb-2">Preferred skills to add:</p>
              <div className="flex flex-wrap gap-2">
                {jd.preferred_skills.slice(0, 8).map((s) => (
                  <span key={s} className="badge badge-yellow">{s}</span>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* ── Integrity Report ──────────────────────────────────────────────── */}
      {integrity && (
        <div className="card mb-8">
          <h3 className="section-title flex items-center gap-2">
            <TrendingUp className="w-4 h-4" />
            Integrity Verification
          </h3>
          <div className="flex items-center gap-4 mb-4">
            {integrity.passed ? (
              <div className="flex items-center gap-2 text-green-400">
                <CheckCircle className="w-5 h-5" />
                <span className="font-medium">All claims verified against original resume</span>
              </div>
            ) : (
              <div className="flex items-center gap-2 text-yellow-400">
                <AlertTriangle className="w-5 h-5" />
                <span className="font-medium">
                  {integrity.errors} error{integrity.errors !== 1 ? 's' : ''},{' '}
                  {integrity.warnings} warning{integrity.warnings !== 1 ? 's' : ''}
                </span>
              </div>
            )}
          </div>
          {integrity.violations.length > 0 && (
            <div className="space-y-2">
              {integrity.violations.map((v, i) => (
                <div
                  key={i}
                  className={`p-3 rounded-lg border text-sm ${
                    v.severity === 'error'
                      ? 'bg-red-900/20 border-red-800 text-red-300'
                      : 'bg-yellow-900/20 border-yellow-800 text-yellow-300'
                  }`}
                >
                  <span className="font-medium capitalize">[{v.section}]</span> {v.issue}
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* ── CTA ─────────────────────────────────────────────────────────────── */}
      <div className="flex justify-center">
        <button
          onClick={() => {
            setCurrentStep('editor')
            navigate(`/editor/${sessionId}`)
          }}
          className="btn-primary flex items-center gap-2 text-base px-8 py-3"
        >
          Review Optimized Resume
          <ArrowRight className="w-4 h-4" />
        </button>
      </div>
    </div>
  )
}
