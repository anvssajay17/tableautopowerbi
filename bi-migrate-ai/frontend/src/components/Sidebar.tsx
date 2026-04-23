import React from 'react'
import { useStore } from '../store/useStore'
import { Upload, LayoutDashboard, CheckSquare, FileDown, HelpCircle } from 'lucide-react'
import { clsx } from 'clsx'

const NAV_ITEMS = [
  { icon: LayoutDashboard, label: 'Dashboard', step: null },
  { icon: Upload, label: 'Upload', step: 1 },
  { icon: CheckSquare, label: 'Review', step: 3 },
  { icon: FileDown, label: 'Export', step: 4 },
]

export const Sidebar: React.FC = () => {
  const { currentStep, setStep, reviewItems } = useStore()
  const pendingCount = reviewItems.filter((r) => r.needs_manual_review).length

  return (
    <aside className="fixed left-0 top-14 bottom-0 w-60 flex flex-col border-r border-border-default z-40"
      style={{ background: '#0D1321' }}>
      <nav className="flex-1 py-4 flex flex-col gap-1 px-2">
        {NAV_ITEMS.map(({ icon: Icon, label, step }) => {
          const isActive = step !== null && step === currentStep
          return (
            <button
              key={label}
              onClick={() => step !== null && setStep(step)}
              className={clsx(
                'flex items-center gap-3 px-3 py-2.5 rounded-input text-sm font-medium transition-all',
                isActive
                  ? 'bg-bg-elevated text-text-primary border-l-2 border-accent-primary'
                  : 'text-text-secondary hover:bg-bg-elevated/60 hover:text-text-primary'
              )}>
              <Icon className="w-4 h-4 flex-shrink-0" />
              <span>{label}</span>
              {label === 'Review' && pendingCount > 0 && (
                <span className="ml-auto text-xs bg-manual/20 text-manual px-1.5 py-0.5 rounded-badge font-mono">
                  {pendingCount}
                </span>
              )}
            </button>
          )
        })}
      </nav>

      <div className="border-t border-border-default p-4 flex flex-col gap-3">
        <a href="#" className="flex items-center gap-2 text-xs text-text-muted hover:text-text-secondary transition-colors">
          <HelpCircle className="w-3.5 h-3.5" />
          Help & Documentation
        </a>
        <a href="https://github.com" target="_blank" rel="noreferrer"
          className="flex items-center gap-2 text-xs text-text-muted hover:text-text-secondary transition-colors">
          <svg className="w-3.5 h-3.5" viewBox="0 0 24 24" fill="currentColor">
            <path d="M12 0C5.374 0 0 5.373 0 12c0 5.302 3.438 9.8 8.207 11.387.599.111.793-.261.793-.577v-2.234c-3.338.726-4.033-1.416-4.033-1.416-.546-1.387-1.333-1.756-1.333-1.756-1.089-.745.083-.729.083-.729 1.205.084 1.839 1.237 1.839 1.237 1.07 1.834 2.807 1.304 3.492.997.107-.775.418-1.305.762-1.604-2.665-.305-5.467-1.334-5.467-5.931 0-1.311.469-2.381 1.236-3.221-.124-.303-.535-1.524.117-3.176 0 0 1.008-.322 3.301 1.23A11.509 11.509 0 0112 5.803c1.02.005 2.047.138 3.006.404 2.291-1.552 3.297-1.23 3.297-1.23.653 1.653.242 2.874.118 3.176.77.84 1.235 1.911 1.235 3.221 0 4.609-2.807 5.624-5.479 5.921.43.372.823 1.102.823 2.222v3.293c0 .319.192.694.801.576C20.566 21.797 24 17.3 24 12c0-6.627-5.373-12-12-12z"/>
          </svg>
          GitHub
        </a>
      </div>
    </aside>
  )
}
