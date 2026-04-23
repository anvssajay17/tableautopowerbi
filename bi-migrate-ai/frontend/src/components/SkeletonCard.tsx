import React from 'react'

export const SkeletonCard: React.FC = () => {
  return (
    <div className="rounded-card border border-border-default bg-bg-card overflow-hidden animate-pulse"
      style={{ borderLeftWidth: 4, borderLeftColor: '#2A3A52' }}>
      <div className="flex items-center gap-3 px-4 py-3">
        <div className="flex-1 flex flex-col gap-2">
          <div className="flex items-center gap-2">
            <div className="h-4 w-32 bg-bg-elevated rounded" />
            <div className="h-4 w-14 bg-bg-elevated rounded-badge" />
          </div>
          <div className="h-3 w-72 bg-bg-elevated rounded" />
        </div>
        <div className="flex gap-1.5">
          <div className="w-7 h-7 rounded-input bg-bg-elevated" />
          <div className="w-7 h-7 rounded-input bg-bg-elevated" />
          <div className="w-7 h-7 rounded-input bg-bg-elevated" />
        </div>
      </div>
    </div>
  )
}
