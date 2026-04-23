import React from 'react'
import { motion } from 'framer-motion'

interface EmptyStateProps {
  title: string
  description?: string
  action?: {
    label: string
    onClick: () => void
  }
}

export const EmptyState: React.FC<EmptyStateProps> = ({ title, description, action }) => {
  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      className="flex flex-col items-center justify-center py-16 gap-4">
      {/* SVG illustration */}
      <svg width="80" height="80" viewBox="0 0 80 80" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="40" cy="40" r="36" fill="#1A2235" stroke="#2A3A52" strokeWidth="2" />
        <rect x="24" y="28" width="32" height="4" rx="2" fill="#2A3A52" />
        <rect x="24" y="38" width="22" height="4" rx="2" fill="#2A3A52" />
        <rect x="24" y="48" width="16" height="4" rx="2" fill="#2A3A52" />
      </svg>
      <div className="flex flex-col items-center gap-1 text-center">
        <h3 className="text-base font-semibold text-text-secondary">{title}</h3>
        {description && <p className="text-sm text-text-muted">{description}</p>}
      </div>
      {action && (
        <button
          onClick={action.onClick}
          className="mt-2 px-4 py-2 bg-accent-primary/20 text-accent-primary rounded-input text-sm font-medium hover:bg-accent-primary/30 transition-colors">
          {action.label}
        </button>
      )}
    </motion.div>
  )
}
