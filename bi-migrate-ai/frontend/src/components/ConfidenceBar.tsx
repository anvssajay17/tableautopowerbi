import React from 'react'

interface ConfidenceBarProps {
  complexity_signal: number
  pattern_match_signal: number
  source_signal: number
  total: number
  band: string
}

const BAND_COLORS: Record<string, string> = {
  HIGH: '#10B981',
  MEDIUM: '#F59E0B',
  REVIEW: '#F97316',
  MANUAL: '#8B5CF6',
}

export const ConfidenceBar: React.FC<ConfidenceBarProps> = ({
  complexity_signal,
  pattern_match_signal,
  source_signal,
  total,
  band,
}) => {
  const rows = [
    { label: 'Complexity Signal', value: complexity_signal, color: complexity_signal >= 0 ? '#3B82F6' : '#EF4444' },
    { label: 'Pattern Match', value: pattern_match_signal, color: '#10B981' },
    { label: 'Source Signal', value: source_signal, color: '#8B5CF6' },
  ]

  const maxVal = 50

  return (
    <div className="flex flex-col gap-3">
      {rows.map(({ label, value, color }) => (
        <div key={label} className="flex items-center gap-3">
          <span className="text-xs text-text-muted w-36 flex-shrink-0">{label}</span>
          <div className="flex-1 h-2 bg-bg-elevated rounded-full overflow-hidden">
            <div
              className="h-full rounded-full transition-all duration-300"
              style={{
                width: `${Math.min(Math.abs(value) / maxVal * 100, 100)}%`,
                background: color,
              }}
            />
          </div>
          <span className="text-xs font-mono text-text-secondary w-12 text-right">
            {value > 0 ? '+' : ''}{value.toFixed(0)}
          </span>
        </div>
      ))}
      <div className="h-px bg-border-default" />
      <div className="flex items-center justify-between">
        <span className="text-xs text-text-muted">Total Score</span>
        <div className="flex items-center gap-2">
          <span className="text-sm font-bold text-text-primary">{total.toFixed(0)}</span>
          <span
            className="px-2 py-0.5 rounded-badge text-xs font-semibold"
            style={{ background: `${BAND_COLORS[band]}20`, color: BAND_COLORS[band] }}>
            {band}
          </span>
        </div>
      </div>
    </div>
  )
}
