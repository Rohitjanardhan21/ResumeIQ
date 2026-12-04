import { useState } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import {
  Download, FileText, FileType, RotateCcw,
  MessageSquare, ChevronDown, ChevronRight, Sparkles, Check
} from 'lucide-react'
import { getOptimizationResult, getInterviewQuestions } from '../api/resume'
import PipelineSteps from '../components/PipelineSteps'
import ScoreRing from '../components/ScoreRing'
import { useAppStore } from '../store/appStore'
import clsx from 'clsx'

// ─── Template definitions ────────────────────────────────────────────────────

const TEMPLATES = [
  {
    id: 'jake',
    name: "Jake's Resume",
    description: 'The most-used engineering resume. Single column, clean rules, right-aligned dates.',
    ref: 'github.com/jakegut/resume',
    refUrl: 'https://github.com/jakegut/resume',
    licence: 'MIT',
    colors: ['#000000', '#333333', '#ffffff'],
    best: 'Software engineering, tech roles',
    preview: (
      <div className="w-full h-full bg-white rounded-md p-2 flex flex-col gap-0.5">
        <div className="h-2.5 font-bold text-center text-gray-900 text-xs flex items-center justify-center tracking-widest">YOUR NAME</div>
        <div className="h-px bg-black mt-0.5" />
        <div className="flex justify-between mt-1">
          <div className="h-1 bg-gray-800 rounded w-1/4" style={{fontSize:'6px'}} />
          <div className="h-1 bg-gray-400 rounded w-1/4" />
        </div>
        <div className="h-px bg-black mt-1" />
        <div className="h-1 bg-gray-700 rounded w-2/3 mt-0.5" />
        <div className="h-0.5 bg-gray-200 rounded w-full" />
        <div className="h-0.5 bg-gray-200 rounded w-5/6" />
        <div className="h-0.5 bg-gray-200 rounded w-4/6" />
        <div className="h-px bg-black mt-1" />
        <div className="h-0.5 bg-gray-200 rounded w-full mt-0.5" />
        <div className="h-0.5 bg-gray-200 rounded w-5/6" />
      </div>
    ),
  },
  {
    id: 'harvard',
    name: 'Harvard Format',
    description: 'Harvard OCS one-page format. Centered name, underlined sections, education first.',
    ref: 'ocs.fas.harvard.edu/resumes-cvs',
    refUrl: 'https://ocs.fas.harvard.edu/resumes-cvs',
    licence: 'Public format',
    colors: ['#000000', '#555555', '#ffffff'],
    best: 'Business, consulting, law, academia',
    preview: (
      <div className="w-full h-full bg-white rounded-md p-2 flex flex-col gap-0.5 items-center">
        <div className="h-2 bg-gray-900 rounded w-1/2" />
        <div className="h-px bg-black w-full mt-0.5" />
        <div className="h-0.5 bg-gray-400 rounded w-3/4" />
        <div className="h-1 bg-gray-800 rounded w-1/3 mt-1 self-start underline" style={{textDecoration:'underline'}} />
        <div className="h-px bg-gray-300 w-full" />
        <div className="flex justify-between w-full mt-0.5">
          <div className="h-0.5 bg-gray-700 rounded w-1/2" />
          <div className="h-0.5 bg-gray-400 rounded w-1/4" />
        </div>
        <div className="h-0.5 bg-gray-200 rounded w-full" />
        <div className="h-0.5 bg-gray-200 rounded w-5/6" />
        <div className="h-1 bg-gray-800 rounded w-1/3 mt-1 self-start" />
        <div className="h-px bg-gray-300 w-full" />
      </div>
    ),
  },
  {
    id: 'awesomecv',
    name: 'Awesome-CV',
    description: 'Coloured header bar, left-accent section rules. Elegant two-tone look.',
    ref: 'github.com/posquit0/Awesome-CV',
    refUrl: 'https://github.com/posquit0/Awesome-CV',
    licence: 'LPPL 1.3c (design inspired)',
    colors: ['#0E76A8', '#222222', '#f5f5f5'],
    best: 'Product, design, senior tech roles',
    preview: (
      <div className="w-full h-full rounded-md overflow-hidden flex flex-col">
        <div className="h-6 flex items-center px-2" style={{ background: '#0E76A8' }}>
          <div className="h-2 bg-white/90 rounded w-2/5" />
          <div className="ml-auto flex flex-col gap-0.5 items-end">
            <div className="h-0.5 bg-white/60 rounded w-10" />
            <div className="h-0.5 bg-white/60 rounded w-8" />
          </div>
        </div>
        <div className="flex-1 bg-white p-1.5 flex flex-col gap-0.5">
          <div className="flex items-center gap-1">
            <div className="w-0.5 h-2.5 rounded" style={{ background: '#0E76A8' }} />
            <div className="h-1 bg-gray-700 rounded w-1/4" />
          </div>
          <div className="h-px bg-gray-100" />
          <div className="flex justify-between">
            <div className="h-0.5 bg-gray-600 rounded w-1/2" />
            <div className="h-0.5 bg-gray-300 rounded w-1/4" />
          </div>
          <div className="h-0.5 bg-gray-200 rounded w-full" />
          <div className="h-0.5 bg-gray-200 rounded w-5/6" />
        </div>
      </div>
    ),
  },
  {
    id: 'jsonresume',
    name: 'JSON Resume Elegant',
    description: 'Clean, typographic. Teal accent colour, section rules, balanced whitespace.',
    ref: 'github.com/mudassir0909/jsonresume-theme-elegant',
    refUrl: 'https://github.com/mudassir0909/jsonresume-theme-elegant',
    licence: 'MIT (design inspired)',
    colors: ['#16a085', '#1a1a1a', '#ffffff'],
    best: 'Full-stack, data, general roles',
    preview: (
      <div className="w-full h-full bg-white rounded-md p-2 flex flex-col gap-0.5">
        <div className="h-2.5 bg-gray-900 rounded w-2/3" />
        <div className="h-0.5 bg-gray-400 rounded w-1/2" />
        <div className="h-0.5 rounded w-full mt-1" style={{ background: '#16a085' }} />
        <div className="h-1 rounded w-1/4 mt-0.5" style={{ color:'#16a085', background:'#16a085', opacity:0.8 }} />
        <div className="h-px bg-gray-100" />
        <div className="flex justify-between mt-0.5">
          <div className="h-0.5 bg-gray-700 rounded w-1/2" />
          <div className="h-0.5 bg-gray-300 rounded w-1/4" />
        </div>
        <div className="h-0.5 bg-gray-200 rounded w-full" />
        <div className="h-0.5 bg-gray-200 rounded w-5/6" />
        <div className="h-0.5 bg-gray-200 rounded w-4/6" />
      </div>
    ),
  },
]

// ─── Component ───────────────────────────────────────────────────────────────

export default function ExportPage() {
  const { sessionId } = useParams<{ sessionId: string }>()
  const navigate = useNavigate()
  const { reset } = useAppStore()
  const [selectedTemplate, setSelectedTemplate] = useState('jake')
  const [showQuestions, setShowQuestions] = useState(false)
  const [expandedSection, setExpandedSection] = useState<string | null>('behavioral')

  const { data: session } = useQuery({
    queryKey: ['session', sessionId],
    queryFn: () => getOptimizationResult(sessionId!),
    enabled: !!sessionId,
  })

  const { data: questions, isLoading: loadingQ, refetch: fetchQ } = useQuery({
    queryKey: ['interview-questions', sessionId],
    queryFn: () => getInterviewQuestions(sessionId!),
    enabled: false,
  })

  const BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8001'
  const pdfUrl  = `${BASE}/api/resumes/sessions/${sessionId}/download/pdf?template=${selectedTemplate}`
  const docxUrl = `${BASE}/api/resumes/sessions/${sessionId}/download/docx`

  const optimized = session?.optimized_resume

  return (
    <div>
      <PipelineSteps current="export" />

      <div className="text-center mb-8">
        <div className="inline-flex items-center gap-2 bg-green-900/30 text-green-400 border border-green-800 rounded-full px-4 py-1.5 text-sm mb-4">
          <Sparkles className="w-4 h-4" />
          Optimization Complete
        </div>
        <h1 className="text-3xl font-bold text-white mb-2">Your Resume is Ready</h1>
        <p className="text-gray-400">Choose a template, then download your resume.</p>
      </div>

      {/* ── Score Summary ──────────────────────────────────────────────────── */}
      {session?.overall_match_score !== undefined && (
        <div className="card flex flex-wrap items-center justify-center gap-10 mb-8">
          <ScoreRing score={session.overall_match_score} size={130} label="Match" />
          {session.match_results && (
            <div className="grid grid-cols-2 gap-4 text-sm">
              {[
                { label: 'Skills',     val: session.match_results.skill_match_score },
                { label: 'Experience', val: session.match_results.experience_match_score },
                { label: 'Education',  val: session.match_results.education_match_score },
                { label: 'Keywords',   val: session.match_results.keyword_coverage },
              ].map(({ label, val }) => (
                <div key={label}>
                  <p className="text-gray-500">{label}</p>
                  <p className="text-white font-semibold text-lg">{val.toFixed(0)}%</p>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* ── Template Picker ────────────────────────────────────────────────── */}
      <div className="card mb-8">
        <h3 className="font-semibold text-white mb-1">Choose a Template</h3>
        <p className="text-gray-500 text-sm mb-5">
          Your content stays the same — only the visual style changes.
        </p>

        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          {TEMPLATES.map((tmpl) => (
            <button
              key={tmpl.id}
              onClick={() => setSelectedTemplate(tmpl.id)}
              className={clsx(
                'relative rounded-xl border-2 p-3 text-left transition-all duration-150',
                selectedTemplate === tmpl.id
                  ? 'border-brand-500 bg-brand-900/20'
                  : 'border-gray-800 hover:border-gray-600 bg-gray-900/50'
              )}
            >
              {/* Mini preview */}
              <div className="w-full h-24 rounded-lg overflow-hidden mb-3 border border-gray-700 bg-white">
                {tmpl.preview}
              </div>

              {/* Selected tick */}
              {selectedTemplate === tmpl.id && (
                <div className="absolute top-2 right-2 w-5 h-5 bg-brand-600 rounded-full flex items-center justify-center">
                  <Check className="w-3 h-3 text-white" />
                </div>
              )}

              {/* Colour dots */}
              <div className="flex gap-1 mb-1.5">
                {tmpl.colors.map((col, i) => (
                  <div key={i} className="w-3 h-3 rounded-full border border-gray-700"
                    style={{ background: col }} />
                ))}
              </div>

              <p className="text-white font-semibold text-sm">{tmpl.name}</p>
              <p className="text-gray-500 text-xs mt-0.5 leading-relaxed">{tmpl.description}</p>
              <p className="text-gray-600 text-xs mt-1">Best for: {tmpl.best}</p>

              {/* Attribution */}
              <a
                href={tmpl.refUrl}
                target="_blank"
                rel="noopener noreferrer"
                onClick={(e) => e.stopPropagation()}
                className="text-brand-600 hover:text-brand-400 text-xs mt-1 block truncate"
              >
                ↗ {tmpl.ref}
              </a>
            </button>
          ))}
        </div>
      </div>

      {/* ── Download Buttons ───────────────────────────────────────────────── */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 mb-8">
        <a
          href={pdfUrl}
          download={`resume_${selectedTemplate}.pdf`}
          className="card flex items-center gap-4 hover:border-brand-700 transition-colors cursor-pointer no-underline group"
        >
          <div className="w-12 h-12 bg-red-900/30 rounded-xl flex items-center justify-center group-hover:bg-red-900/50 transition-colors">
            <FileType className="w-6 h-6 text-red-400" />
          </div>
          <div className="flex-1">
            <p className="text-white font-semibold">Download PDF</p>
            <p className="text-gray-500 text-sm capitalize">{selectedTemplate} template · ATS-compatible</p>
          </div>
          <Download className="w-5 h-5 text-gray-500 group-hover:text-white transition-colors" />
        </a>

        <a
          href={docxUrl}
          download="resume.docx"
          className="card flex items-center gap-4 hover:border-brand-700 transition-colors cursor-pointer no-underline group"
        >
          <div className="w-12 h-12 bg-blue-900/30 rounded-xl flex items-center justify-center group-hover:bg-blue-900/50 transition-colors">
            <FileText className="w-6 h-6 text-blue-400" />
          </div>
          <div className="flex-1">
            <p className="text-white font-semibold">Download DOCX</p>
            <p className="text-gray-500 text-sm">Editable Word document</p>
          </div>
          <Download className="w-5 h-5 text-gray-500 group-hover:text-white transition-colors" />
        </a>
      </div>

      {/* ── Resume Text Preview ────────────────────────────────────────────── */}
      {optimized && (
        <div className="card mb-8">
          <h3 className="section-title">Content Preview</h3>
          <div className="text-center border-b border-gray-800 pb-4 mb-4">
            <h2 className="text-xl font-bold text-white">{optimized.contact?.name}</h2>
            <p className="text-gray-400 text-sm mt-1">
              {[optimized.contact?.email, optimized.contact?.phone, optimized.contact?.location]
                .filter(Boolean).join(' · ')}
            </p>
          </div>
          {optimized.summary && (
            <div className="mb-4">
              <p className="section-title">Summary</p>
              <p className="text-gray-300 text-sm leading-relaxed">{optimized.summary}</p>
            </div>
          )}
          {optimized.skills?.length > 0 && (
            <div className="mb-4">
              <p className="section-title">Skills</p>
              <div className="flex flex-wrap gap-1.5">
                {optimized.skills.map((s: string) => (
                  <span key={s} className="badge badge-blue">{s}</span>
                ))}
              </div>
            </div>
          )}
          {optimized.experience?.slice(0, 2).map((job: any, i: number) => (
            <div key={i} className="mb-4">
              <div className="flex justify-between items-baseline">
                <span className="text-white font-medium text-sm">{job.title} — {job.company}</span>
                <span className="text-gray-600 text-xs">
                  {job.start_date}{job.end_date ? ` – ${job.end_date}` : ''}
                </span>
              </div>
              <ul className="mt-1 space-y-1">
                {job.bullets?.slice(0, 3).map((b: any, bi: number) => (
                  <li key={bi} className="text-gray-400 text-xs pl-3 border-l border-gray-800">
                    {b?.optimized || b?.original || String(b)}
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      )}

      {/* ── Interview Questions ────────────────────────────────────────────── */}
      <div className="card mb-8">
        <div className="flex items-center justify-between">
          <div>
            <h3 className="font-semibold text-white flex items-center gap-2">
              <MessageSquare className="w-4 h-4 text-brand-400" />
              Interview Intelligence
            </h3>
            <p className="text-gray-500 text-sm mt-0.5">
              AI-generated questions tailored to your resume and this role
            </p>
          </div>
          {!showQuestions && (
            <button onClick={() => { setShowQuestions(true); fetchQ() }} className="btn-secondary text-sm">
              Generate Questions
            </button>
          )}
        </div>
        {showQuestions && (
          <div className="mt-4 space-y-3">
            {loadingQ ? (
              <div className="flex items-center gap-2 text-gray-400 text-sm py-4">
                <div className="w-4 h-4 border-2 border-brand-400 border-t-transparent rounded-full animate-spin" />
                Generating questions…
              </div>
            ) : questions ? (
              Object.entries(questions).map(([cat, qs]: [string, any]) => (
                <div key={cat} className="border border-gray-800 rounded-lg overflow-hidden">
                  <button
                    onClick={() => setExpandedSection(expandedSection === cat ? null : cat)}
                    className="w-full flex items-center justify-between px-4 py-3 text-left hover:bg-gray-800 transition-colors"
                  >
                    <span className="text-sm font-medium capitalize text-white">{cat}</span>
                    {expandedSection === cat
                      ? <ChevronDown className="w-4 h-4 text-gray-400" />
                      : <ChevronRight className="w-4 h-4 text-gray-400" />}
                  </button>
                  {expandedSection === cat && (
                    <div className="px-4 pb-4 space-y-2">
                      {(qs as string[]).map((q, i) => (
                        <div key={i} className="flex gap-3 text-sm">
                          <span className="text-brand-500 font-mono text-xs mt-0.5">{i+1}.</span>
                          <p className="text-gray-300">{q}</p>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              ))
            ) : null}
          </div>
        )}
      </div>

      {/* ── Start Over ─────────────────────────────────────────────────────── */}
      <div className="flex justify-center">
        <button
          onClick={() => { reset(); navigate('/') }}
          className="btn-ghost flex items-center gap-2 text-sm"
        >
          <RotateCcw className="w-4 h-4" />
          Optimize Another Resume
        </button>
      </div>
    </div>
  )
}
