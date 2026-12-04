import clsx from 'clsx'

type Status =
  | 'uploaded' | 'parsing' | 'parsed' | 'error'
  | 'pending' | 'analyzing' | 'matching' | 'optimizing' | 'verifying' | 'completed'

const STATUS_CONFIG: Record<Status, { label: string; className: string }> = {
  uploaded:   { label: 'Uploaded',   className: 'badge-blue' },
  parsing:    { label: 'Parsing…',   className: 'badge-yellow' },
  parsed:     { label: 'Parsed',     className: 'badge-green' },
  error:      { label: 'Error',      className: 'badge-red' },
  pending:    { label: 'Pending',    className: 'badge-blue' },
  analyzing:  { label: 'Analyzing…', className: 'badge-yellow' },
  matching:   { label: 'Matching…',  className: 'badge-yellow' },
  optimizing: { label: 'Optimizing…',className: 'badge-yellow' },
  verifying:  { label: 'Verifying…', className: 'badge-yellow' },
  completed:  { label: 'Completed',  className: 'badge-green' },
}

export default function StatusBadge({ status }: { status: string }) {
  const config = STATUS_CONFIG[status as Status] ?? { label: status, className: 'badge-blue' }
  return <span className={config.className}>{config.label}</span>
}
