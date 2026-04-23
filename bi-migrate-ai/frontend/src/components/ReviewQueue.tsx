import React, { useState } from 'react'
import { Search, ShieldAlert, CheckCheck } from 'lucide-react'
import { useStore } from '../store/useStore'
import { FormulaCard } from './FormulaCard'
import { VisualCard } from './VisualCard'
import { FilterCard } from './FilterCard'
import { EmptyState } from './EmptyState'
import { TranslationResult, VisualMapping, FilterMapping } from '../types'

type Tab = 'formulas' | 'visuals' | 'filters'

export const ReviewQueue: React.FC = () => {
  const { reviewItems, searchQuery, setSearchQuery, riskModeEnabled, setRiskMode, approveItem, setStep, addToast } = useStore()
  const [activeTab, setActiveTab] = useState<Tab>('formulas')

  const allItems = reviewItems as unknown as Array<TranslationResult | VisualMapping | FilterMapping>
  const formulas = allItems.filter(i => i.item_type === 'formula') as TranslationResult[]
  const visuals = allItems.filter(i => i.item_type === 'visual') as VisualMapping[]
  const filters = allItems.filter(i => i.item_type === 'filter') as FilterMapping[]

  const BAND_ORDER = ['MANUAL', 'REVIEW', 'MEDIUM', 'HIGH']

  const filteredFormulas = formulas
    .filter(f =>
      !searchQuery ||
      f.field_name.toLowerCase().includes(searchQuery.toLowerCase()) ||
      f.tableau_formula.toLowerCase().includes(searchQuery.toLowerCase())
    )
    .filter(f => !riskModeEnabled || f.confidence_band !== 'HIGH')
    .sort((a, b) => BAND_ORDER.indexOf(a.confidence_band) - BAND_ORDER.indexOf(b.confidence_band))

  const handleApproveAll = () => {
    const highItems = filteredFormulas.filter(f => f.confidence_band === 'HIGH')
    if (highItems.length === 0) {
      addToast({ type: 'warning', message: 'No HIGH confidence items to approve. Review MEDIUM and REVIEW items manually.' })
      return
    }
    highItems.forEach(f => approveItem(f.id))
    addToast({ type: 'success', message: `Approved ${highItems.length} HIGH confidence formula${highItems.length > 1 ? 's' : ''}.` })
  }

  const handleProceedToExport = () => {
    setStep(4)
  }

  const tabs: { key: Tab; label: string; count: number }[] = [
    { key: 'formulas', label: 'Formulas', count: formulas.length },
    { key: 'visuals', label: 'Visuals', count: visuals.length },
    { key: 'filters', label: 'Filters', count: filters.length },
  ]

  const bands = ['HIGH', 'MEDIUM', 'REVIEW', 'MANUAL']
  const bandColors: Record<string, string> = {
    HIGH: '#10B981', MEDIUM: '#F59E0B', REVIEW: '#F97316', MANUAL: '#8B5CF6',
  }

  return (
    <div className="flex flex-col gap-4 w-full max-w-6xl mx-auto">
      {/* Top bar */}
      <div className="flex items-center gap-4 flex-wrap">
        <h2 className="text-lg font-semibold text-text-primary">Review Queue</h2>

        {/* Distribution bar */}
        {formulas.length > 0 && (
          <div className="flex items-center gap-1 flex-1 max-w-xs h-2 rounded-full overflow-hidden">
            {bands.map(band => {
              const count = formulas.filter(f => f.confidence_band === band).length
              const pct = (count / formulas.length) * 100
              if (pct === 0) return null
              return (
                <div key={band} title={`${band}: ${count}`}
                  style={{ width: `${pct}%`, background: bandColors[band] }}
                  className="h-full" />
              )
            })}
          </div>
        )}

        {/* Search */}
        <div className="relative ml-auto">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-text-muted" />
          <input
            type="text"
            placeholder="Search fields..."
            value={searchQuery}
            onChange={e => setSearchQuery(e.target.value)}
            className="bg-bg-elevated border border-border-default rounded-input pl-9 pr-4 py-2 text-sm text-text-primary placeholder-text-muted outline-none focus:border-accent-primary transition-colors w-56"
          />
        </div>

        {/* Risk mode */}
        <button
          onClick={() => setRiskMode(!riskModeEnabled)}
          className={`flex items-center gap-2 px-3 py-2 rounded-input text-sm font-medium border transition-colors ${
            riskModeEnabled
              ? 'bg-warning/20 border-warning/50 text-warning'
              : 'border-border-default text-text-muted hover:border-border-strong'
          }`}>
          <ShieldAlert className="w-4 h-4" />
          Risk Mode
        </button>

        {/* Approve all HIGH */}
        {activeTab === 'formulas' && (
          <button
            onClick={handleApproveAll}
            className="flex items-center gap-2 px-3 py-2 rounded-input text-sm font-medium border border-success/40 text-success bg-success/10 hover:bg-success/20 transition-colors">
            <CheckCheck className="w-4 h-4" />
            Approve All HIGH
          </button>
        )}

        {/* Proceed to Export */}
        <button
          onClick={handleProceedToExport}
          className="flex items-center gap-2 px-4 py-2 rounded-input text-sm font-semibold bg-accent-primary text-white hover:bg-blue-600 transition-colors shadow-[0_0_16px_rgba(59,130,246,0.35)]">
          Export →
        </button>
      </div>

      {/* Tabs */}
      <div className="flex gap-0 border-b border-border-default">
        {tabs.map(tab => (
          <button
            key={tab.key}
            onClick={() => setActiveTab(tab.key)}
            className={`px-4 py-2.5 text-sm font-medium transition-colors border-b-2 -mb-px ${
              activeTab === tab.key
                ? 'border-accent-primary text-accent-primary'
                : 'border-transparent text-text-muted hover:text-text-secondary'
            }`}>
            {tab.label}
            <span className={`ml-2 text-xs ${
              activeTab === tab.key ? 'text-accent-primary' : 'text-text-muted'
            }`}>{tab.count}</span>
          </button>
        ))}
      </div>

      {/* Content */}
      <div className="flex flex-col gap-3 pb-8">
        {activeTab === 'formulas' && (
          filteredFormulas.length === 0
            ? <EmptyState title="No formulas found" description={searchQuery ? 'Try a different search term' : 'No formulas in this workbook'} />
            : filteredFormulas.map((item, i) => <FormulaCard key={item.id} item={item} index={i} />)
        )}
        {activeTab === 'visuals' && (
          visuals.length === 0
            ? <EmptyState title="No visuals found" description="No visual mappings in this workbook" />
            : visuals.map((item, i) => <VisualCard key={item.id || i} item={item} index={i} />)
        )}
        {activeTab === 'filters' && (
          filters.length === 0
            ? <EmptyState title="No filters found" description="No filters in this workbook" />
            : filters.map((item, i) => <FilterCard key={item.id || i} item={item} index={i} />)
        )}
      </div>
    </div>
  )
}
