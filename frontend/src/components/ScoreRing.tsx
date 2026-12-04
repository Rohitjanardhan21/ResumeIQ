interface ScoreRingProps {
  score: number
  size?: number
  label?: string
  color?: string
}

export default function ScoreRing({
  score,
  size = 120,
  label = 'Match',
  color = '#3b82f6',
}: ScoreRingProps) {
  const radius = (size - 16) / 2
  const circumference = 2 * Math.PI * radius
  const offset = circumference - (score / 100) * circumference

  const getColor = () => {
    if (score >= 75) return '#22c55e'
    if (score >= 50) return '#f59e0b'
    return '#ef4444'
  }

  const ringColor = getColor()

  return (
    <div className="flex flex-col items-center gap-1">
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`}>
        {/* Background track */}
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke="#1f2937"
          strokeWidth={8}
        />
        {/* Score fill */}
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke={ringColor}
          strokeWidth={8}
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={offset}
          transform={`rotate(-90 ${size / 2} ${size / 2})`}
          style={{ transition: 'stroke-dashoffset 1s ease-out' }}
        />
        {/* Score text */}
        <text
          x={size / 2}
          y={size / 2 - 4}
          textAnchor="middle"
          dominantBaseline="middle"
          fill="white"
          fontSize={size / 5}
          fontWeight="700"
        >
          {Math.round(score)}%
        </text>
        <text
          x={size / 2}
          y={size / 2 + size / 8}
          textAnchor="middle"
          fill="#9ca3af"
          fontSize={size / 10}
        >
          {label}
        </text>
      </svg>
    </div>
  )
}
