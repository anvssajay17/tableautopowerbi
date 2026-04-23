import React from 'react'
import { useStore } from '../store/useStore'
import { Settings } from 'lucide-react'

const STEPS = ['Upload', 'Processing', 'Review', 'Export']

export const TopBar: React.FC = () => {
  const currentStep = useStore((s) => s.currentStep)

  return (
    <header className="fixed top-0 left-0 right-0 h-14 z-50 flex items-center px-6 border-b border-border-default"
      style={{ background: '#0D1321' }}>
      {/* Logo */}
      <div className="flex items-center gap-3 min-w-[220px]">
        <svg width="28" height="28" viewBox="0 0 28 28" fill="none">
          <rect x="2" y="10" width="8" height="16" rx="2" fill="#3B82F6" />
          <rect x="12" y="6" width="8" height="20" rx="2" fill="#60A5FA" opacity="0.8" />
          <rect x="22" y="2" width="4" height="24" rx="2" fill="#93C5FD" opacity="0.6" />
        </svg>
        <span className="font-semibold text-text-primary text-base tracking-tight">BI Migrate AI</span>
        <span className="text-xs text-text-muted font-mono ml-1">V1</span>
      </div>

      {/* Stepper */}
      <div className="flex-1 flex justify-center">
        <div className="flex items-center gap-0">
          {STEPS.map((label, i) => {
            const step = i + 1
            const isActive = step === currentStep
            const isCompleted = step < currentStep
            return (
              <React.Fragment key={label}>
                <div className="flex flex-col items-center px-4 py-1 relative">
                  <span className={`text-sm font-medium transition-colors ${
                    isActive ? 'text-text-primary' : isCompleted ? 'text-text-muted' : 'text-text-muted'
                  }`}>
                    {isCompleted ? (
                      <span className="flex items-center gap-1">
                        <svg className="w-3 h-3 text-success" viewBox="0 0 12 12" fill="currentColor">
                          <path d="M10 3L5 8.5 2 5.5" stroke="currentColor" strokeWidth="1.5" fill="none" strokeLinecap="round"/>
                        </svg>
                        {label}
                      </span>
                    ) : label}
                  </span>
                  {isActive && (
                    <div className="absolute bottom-0 left-2 right-2 h-0.5 bg-accent-primary rounded-full" />
                  )}
                </div>
                {i < STEPS.length - 1 && (
                  <div className="w-8 h-px bg-border-default" />
                )}
              </React.Fragment>
            )
          })}
        </div>
      </div>

      {/* Right */}
      <div className="flex items-center gap-3 min-w-[220px] justify-end">
        <div className="px-3 py-1 rounded-full bg-accent-primary/20 border border-accent-primary/30 text-xs text-accent-primary font-medium">
          V1 — Rule Engine
        </div>
        <button className="p-2 rounded-input text-text-muted hover:text-text-primary hover:bg-bg-elevated transition-colors">
          <Settings className="w-4 h-4" />
        </button>
      </div>
    </header>
  )
}
