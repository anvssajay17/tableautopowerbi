import React, { useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Check, X, Pencil, Copy, ChevronDown, ChevronUp, AlertTriangle, Info, AlertCircle } from 'lucide-react'
import { TranslationResult } from '../types'
import { ConfidenceBar } from './ConfidenceBar'
import { useStore } from '../store/useStore'
import { submitFeedback } from '../api/client'
import { clsx } from 'clsx'

const BAND_BORDER: Record<string, string> = {
  HIGH: '#10B981',
  MEDIUM: '#F59E0B',
  REVIEW: '#F97316',
  MANUAL: '#8B5CF6',
}
const BAND_BG: Record<string, string> = {
  HIGH: 'rgba(16,185,129,0.15)',
  MEDIUM: 'rgba(245,158,11,0.15)',
  REVIEW: 'rgba(249,115,22,0.15)',
  MANUAL: 'rgba(139,92,246,0.15)',
}

interface FormulaCardProps {
  item: TranslationResult
  index: number
}

export const FormulaCard: React.FC<FormulaCardProps> = ({ item, index }) => {
  const [expanded, setExpanded] = useState(false)
  const [editMode, setEditMode] = useState(false)
  const [editedDax, setEditedDax] = useState(item.dax_formula)
  const [activeTab, setActiveTab] = useState<'confidence' | 'warnings'>('confidence')
  const [copied, setCopied] = useState(false)
  const { approveItem, rejectItem, approvedItems, rejectedItems, addToast } = useStore()

  const isApproved = approvedItems.has(item.id)
  const isRejected = rejectedItems.has(item.id)
  const band = item.confidence_band

  const handleApprove = async (e: React.MouseEvent) => {
    e.stopPropagation()
    approveItem(item.id)
    await submitFeedback({ reproducibility_id: item.id, action: 'approve' })
    addToast({ type: 'success', message: `Approved: ${item.field_name}` })
  }

  const handleReject = async (e: React.MouseEvent) => {
    e.stopPropagation()
    rejectItem(item.id)
    await submitFeedback({ reproducibility_id: item.id, action: 'reject' })
    addToast({ type: 'warning', message: `Rejected: ${item.field_name}` })
  }

  const handleCopy = (e: React.MouseEvent) => {
    e.stopPropagation()
    navigator.clipboard.writeText(item.dax_formula)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  const handleEdit = (e: React.MouseEvent) => {
    e.stopPropagation()
    setEditMode(true)
    setExpanded(true)
  }

  const handleSaveEdit = async () => {
    await submitFeedback({ reproducibility_id: item.id, action: 'edit', corrected_dax: editedDax })
    setEditMode(false)
    addToast({ type: 'success', message: 'Correction saved' })
  }

  return (
    <motion.div
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: index * 0.04, duration: 0.25 }}
      className={`rounded-card border bg-bg-card transition-all ${
        isApproved ? 'border-success/40' : isRejected ? 'border-error/30' : 'border-border-default'
      }`}
      style={{ borderLeftWidth: 4, borderLeftColor: BAND_BORDER[band] || '#3B82F6' }}>
      {/* Header row */}
      <div
        className="flex items-center gap-3 px-4 py-3 cursor-pointer hover:bg-bg-elevated/40 transition-colors"
        onClick={() => setExpanded(!expanded)}>
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2">
            <span className="text-sm font-semibold text-text-primary truncate">{item.field_name}</span>
            <span
              className="px-1.5 py-0.5 rounded-badge text-xs font-medium flex-shrink-0"
              style={{ background: BAND_BG[band], color: BAND_BORDER[band] }}>
              {band}
            </span>
            <span className="px-1.5 py-0.5 rounded-badge text-xs bg-bg-elevated text-text-muted font-mono flex-shrink-0">
              {item.translation_source === 'seed_memory' ? 'mem' : item.translation_source === 'rule_engine' ? 'rule' : 'manual'}
            </span>
          </div>
          <p className="text-xs text-text-muted font-mono truncate mt-0.5 max-w-lg">{item.tableau_formula}</p>
        </div>
        <div className="flex items-center gap-1.5 flex-shrink-0">
          <button
            onClick={handleApprove}
            className={clsx(
              'p-1.5 rounded-input transition-colors',
              isApproved ? 'bg-success/20 text-success' : 'hover:bg-success/10 text-text-muted hover:text-success'
            )}>
            <Check className="w-3.5 h-3.5" />
          </button>
          <button
            onClick={handleReject}
            className={clsx(
              'p-1.5 rounded-input transition-colors',
              isRejected ? 'bg-error/20 text-error' : 'hover:bg-error/10 text-text-muted hover:text-error'
            )}>
            <X className="w-3.5 h-3.5" />
          </button>
          <button
            onClick={handleEdit}
            className="p-1.5 rounded-input text-text-muted hover:text-text-secondary hover:bg-bg-elevated transition-colors">
            <Pencil className="w-3.5 h-3.5" />
          </button>
          {expanded ? <ChevronUp className="w-4 h-4 text-text-muted" /> : <ChevronDown className="w-4 h-4 text-text-muted" />}
        </div>
      </div>

      {/* Expanded panel */}
      <AnimatePresence>
        {expanded && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.25 }}
            className="overflow-hidden">
            <div className="border-t border-border-default p-4 flex flex-col gap-4">
              {/* DAX code block */}
              {editMode ? (
                <div className="flex flex-col gap-2">
                  <textarea
                    value={editedDax}
                    onChange={(e) => setEditedDax(e.target.value)}
                    className="w-full h-28 bg-bg-elevated border border-accent-primary rounded-input p-3 font-mono text-xs text-text-primary resize-none outline-none"
                  />
                  <div className="flex gap-2">
                    <button onClick={handleSaveEdit}
                      className="px-3 py-1.5 bg-success/20 text-success rounded-input text-xs font-medium hover:bg-success/30 transition-colors">
                      Save & Rerun
                    </button>
                    <button onClick={() => setEditMode(false)}
                      className="px-3 py-1.5 bg-bg-elevated text-text-muted rounded-input text-xs font-medium hover:bg-border-default transition-colors">
                      Cancel
                    </button>
                  </div>
                </div>
              ) : (
                <div className="relative">
                  <div className="bg-bg-elevated rounded-input overflow-x-auto" style={{ maxHeight: '10rem' }}>
                    <pre className="p-3 text-xs font-mono text-text-primary whitespace-pre-wrap break-words leading-relaxed">
                      {item.dax_formula}
                    </pre>
                  </div>
                  <button
                    onClick={handleCopy}
                    className="absolute top-2 right-2 p-1.5 rounded-badge bg-bg-card hover:bg-border-default text-text-muted hover:text-text-primary transition-colors">
                    <Copy className="w-3 h-3" />
                  </button>
                  {copied && (
                    <span className="absolute top-2 right-9 text-xs text-success">Copied!</span>
                  )}
                </div>
              )}

              {/* Tabs */}
              <div className="flex gap-1 border-b border-border-default pb-2">
                {(['confidence', 'warnings'] as const).map((tab) => {
                  const warnCount = tab === 'warnings' ? item.warnings.length : 0
                  return (
                    <button
                      key={tab}
                      onClick={() => setActiveTab(tab)}
                      className={clsx(
                        'px-3 py-1 rounded-input text-xs font-medium capitalize transition-colors',
                        activeTab === tab
                          ? 'bg-accent-primary/20 text-accent-primary'
                          : 'text-text-muted hover:text-text-secondary'
                      )}>
                      {tab === 'confidence' ? 'Confidence' : 'Warnings'}
                      {warnCount > 0 && (
                        <span className={clsx(
                          'ml-1.5 px-1.5 py-0.5 rounded-full text-[10px] font-bold',
                          warnCount <= 1 ? 'bg-warning/20 text-warning' : 'bg-error/20 text-error'
                        )}>{warnCount}</span>
                      )}
                    </button>
                  )
                })}
              </div>

              {activeTab === 'confidence' && (
                <ConfidenceBar
                  complexity_signal={item.confidence_breakdown.complexity_signal}
                  pattern_match_signal={item.confidence_breakdown.pattern_match_signal}
                  source_signal={item.confidence_breakdown.source_signal}
                  total={item.confidence_breakdown.total}
                  band={item.confidence_band}
                />
              )}

              {activeTab === 'warnings' && (
                <div className="flex flex-col gap-2">
                  {item.warnings.length === 0 ? (
                    <p className="text-xs text-text-muted">No warnings — translation looks clean.</p>
                  ) : (
                    item.warnings.map((w, i) => {
                      const isError = w.toLowerCase().includes('unknown') || w.toLowerCase().includes('error')
                      const isInfo = w.toLowerCase().includes('divide') || w.toLowerCase().includes('info')
                      return (
                        <div key={i} className={clsx(
                          'flex items-start gap-2 text-xs rounded-input px-3 py-2',
                          isError ? 'bg-error/10 text-error' : isInfo ? 'bg-accent-primary/10 text-accent-primary' : 'bg-warning/10 text-warning'
                        )}>
                          {isError
                            ? <AlertCircle className="w-3.5 h-3.5 flex-shrink-0 mt-0.5" />
                            : isInfo
                              ? <Info className="w-3.5 h-3.5 flex-shrink-0 mt-0.5" />
                              : <AlertTriangle className="w-3.5 h-3.5 flex-shrink-0 mt-0.5" />}
                          <span>{w}</span>
                        </div>
                      )
                    })
                  )}
                </div>
              )}

              {/* Repro ID */}
              <p className="text-xs font-mono text-text-muted">ID: {item.id}</p>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </motion.div>
  )
}
