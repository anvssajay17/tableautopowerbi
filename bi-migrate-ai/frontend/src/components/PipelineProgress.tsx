import React, { useEffect } from 'react'
import { motion } from 'framer-motion'
import { CheckCircle, XCircle, Loader2, Circle } from 'lucide-react'
import { useStore } from '../store/useStore'
import { useWebSocket } from '../hooks/useWebSocket'
import { getReviewItems } from '../api/client'

const STAGES = [
  'Parsing Tableau XML',
  'Extracting visual styles and encodings',
  'Detecting table calculation partitions',
  'Building formula dependency graph',
  'Classifying formulas',
  'Translating calculated fields to DAX (rule engine)',
  'Mapping visual types and styling',
  'Mapping filters to slicers',
  'Reconstructing dashboard layout',
  'Processing data connections',
  'Assembling Power BI file',
]

export const PipelineProgress: React.FC = () => {
  const { jobId, migrationStatus, setReviewItems, setStep } = useStore()
  useWebSocket(jobId)

  const { currentStage, stageName, status, totalFormulas, translatedFormulas, manualItems, logMessages, errorMessage } = migrationStatus

  useEffect(() => {
    if (status === 'completed' && jobId) {
      getReviewItems(jobId).then((data) => {
        setReviewItems(data.items || [])
      }).catch(() => {})
    }
  }, [status, jobId, setReviewItems])

  const progress = totalFormulas > 0 ? Math.round((translatedFormulas / totalFormulas) * 100) : 0

  return (
    <div className="flex gap-6 w-full max-w-6xl mx-auto">
      {/* Left: Timeline */}
      <div className="flex-1">
        <div className="flex items-center gap-3 mb-6">
          <h2 className="text-lg font-semibold text-text-primary">
            {status === 'completed' ? 'Migration Complete' : 'Migrating...'}
          </h2>
          <span className={`px-2.5 py-0.5 rounded-badge text-xs font-medium ${
            status === 'completed' ? 'bg-success/20 text-success' :
            status === 'failed' ? 'bg-error/20 text-error' :
            'bg-accent-primary/20 text-accent-primary'
          }`}>
            {status === 'completed' ? 'Done' : status === 'failed' ? 'Failed' : 'Running'}
          </span>
        </div>

        {status === 'completed' ? (
          <motion.div
            initial={{ opacity: 0, scale: 0.95 }}
            animate={{ opacity: 1, scale: 1 }}
            className="flex flex-col items-center justify-center py-16 gap-4">
            <CheckCircle className="w-16 h-16 text-success" />
            <h3 className="text-xl font-semibold text-text-primary">Migration Complete</h3>
            <p className="text-text-secondary text-sm">Your Power BI file is ready for review before export.</p>
            <button
              onClick={async () => {
                if (jobId) {
                  try {
                    const data = await getReviewItems(jobId)
                    setReviewItems(data.items || [])
                  } catch { /* items will be loaded by App.tsx effect */ }
                }
                setStep(3)
              }}
              className="mt-4 px-6 py-3 bg-accent-primary hover:bg-blue-600 text-white font-semibold rounded-lg transition-colors"
            >
              Continue to Review →
            </button>
          </motion.div>
        ) : (
          <div className="relative flex flex-col gap-0">
            {STAGES.map((stage, i) => {
              const stageNum = i + 1
              const isCompleted = stageNum < currentStage
              const isRunning = stageNum === currentStage && status === 'running'
              const isFailed = status === 'failed' && stageNum === currentStage
              const isPending = stageNum > currentStage

              return (
                <div key={stage} className="flex gap-4 relative">
                  {/* Connector line */}
                  {i < STAGES.length - 1 && (
                    <div className={`absolute left-[11px] top-8 w-0.5 h-full ${
                      isCompleted ? 'bg-accent-primary' : 'bg-border-default'
                    }`} />
                  )}

                  {/* Stage indicator */}
                  <div className="flex-shrink-0 w-6 h-6 mt-3 flex items-center justify-center z-10">
                    {isFailed ? (
                      <XCircle className="w-5 h-5 text-error" />
                    ) : isCompleted ? (
                      <CheckCircle className="w-5 h-5 text-success" />
                    ) : isRunning ? (
                      <Loader2 className="w-5 h-5 text-accent-primary animate-spin" />
                    ) : (
                      <Circle className="w-5 h-5 text-border-default" />
                    )}
                  </div>

                  {/* Stage label */}
                  <div className={`flex-1 py-3 px-3 mb-1 rounded-input transition-colors ${
                    isRunning ? 'bg-bg-elevated' : ''
                  }`}>
                    <p className={`text-sm font-medium ${
                      isRunning ? 'text-text-primary' :
                      isCompleted ? 'text-success' :
                      'text-text-muted'
                    }`}>
                      Stage {stageNum}: {stage}
                    </p>
                  </div>
                </div>
              )
            })}
          </div>
        )}
      </div>

      {/* Right: Stats + Log */}
      <div className="w-80 flex flex-col gap-4">
        {/* Stats card */}
        <div className="bg-bg-card border border-border-default rounded-card p-4 flex flex-col gap-4">
          <h3 className="text-sm font-semibold text-text-primary">Live Stats</h3>

          <div className="grid grid-cols-2 gap-3">
            <div className="bg-bg-elevated rounded-input p-3">
              <div className="text-xl font-bold text-text-primary">{totalFormulas}</div>
              <div className="text-xs text-text-muted">Formulas Found</div>
            </div>
            <div className="bg-bg-elevated rounded-input p-3">
              <div className="text-xl font-bold text-success">{translatedFormulas}</div>
              <div className="text-xs text-text-muted">Translated</div>
            </div>
            <div className="bg-bg-elevated rounded-input p-3 col-span-2">
              <div className="text-xl font-bold text-manual">{manualItems}</div>
              <div className="text-xs text-text-muted">Manual Review Required</div>
            </div>
          </div>

          {/* Progress bar */}
          <div>
            <div className="flex justify-between text-xs text-text-muted mb-1">
              <span>Translation progress</span>
              <span>{progress}%</span>
            </div>
            <div className="h-2 bg-bg-elevated rounded-full overflow-hidden">
              <motion.div
                className="h-full bg-accent-primary rounded-full"
                animate={{ width: `${progress}%` }}
                transition={{ duration: 0.3 }}
              />
            </div>
          </div>
        </div>

        {/* Live log */}
        <div className="bg-bg-card border border-border-default rounded-card p-3 flex flex-col gap-2">
          <h3 className="text-xs font-semibold text-text-secondary">Live Log</h3>
          <div className="h-48 overflow-y-auto flex flex-col gap-0.5 scroll-smooth">
            {logMessages.length === 0 ? (
              <p className="text-xs text-text-muted font-mono">Waiting for pipeline to start...</p>
            ) : (
              logMessages.map((msg, i) => (
                <p key={i} className="text-xs text-text-muted font-mono leading-tight">
                  {msg}
                </p>
              ))
            )}
          </div>
        </div>

        {errorMessage && (
          <div className="bg-error/10 border border-error/30 rounded-card p-3">
            <p className="text-xs text-error font-medium">Error: {errorMessage}</p>
          </div>
        )}
      </div>
    </div>
  )
}
