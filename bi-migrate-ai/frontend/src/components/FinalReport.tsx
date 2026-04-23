import React from 'react'
import { motion } from 'framer-motion'
import { PieChart, Pie, Cell, Tooltip, ResponsiveContainer, Legend } from 'recharts'
import { Download, AlertTriangle } from 'lucide-react'
import { useStore } from '../store/useStore'
import { downloadPbix, getReport } from '../api/client'
import { useQuery } from '@tanstack/react-query'

const BAND_COLORS: Record<string, string> = {
  HIGH: '#10B981',
  MEDIUM: '#F59E0B',
  REVIEW: '#F97316',
  MANUAL: '#8B5CF6',
}

export const FinalReport: React.FC = () => {
  const { jobId, approvedItems, rejectedItems } = useStore()

  const { data: report } = useQuery({
    queryKey: ['report', jobId],
    queryFn: () => getReport(jobId!),
    enabled: !!jobId,
  })

  const handleDownload = async () => {
    if (!jobId) return
    const blob = await downloadPbix(jobId)
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = 'pbi-migration-package.zip'
    a.click()
    URL.revokeObjectURL(url)
  }

  if (!report) return null

  const donutData = (() => {
    // Try confidence_distribution dict first, fall back to individual count fields
    if (report.confidence_distribution && Object.keys(report.confidence_distribution).length > 0) {
      return Object.entries(report.confidence_distribution).map(([band, count]) => ({
        name: band, value: count as number, color: BAND_COLORS[band] || '#3B82F6',
      }))
    }
    return [
      { name: 'HIGH', value: report.high_confidence_count ?? 0, color: BAND_COLORS.HIGH },
      { name: 'MEDIUM', value: report.medium_confidence_count ?? 0, color: BAND_COLORS.MEDIUM },
      { name: 'REVIEW', value: report.review_count ?? 0, color: BAND_COLORS.REVIEW },
      { name: 'MANUAL', value: report.manual_count ?? 0, color: BAND_COLORS.MANUAL },
    ].filter(d => d.value > 0)
  })()

  const stats = [
    { label: 'Total Fields', value: report.total_calculated_fields ?? report.total_fields ?? 0, color: 'text-text-primary' },
    { label: 'Translated', value: report.translated_count ?? 0, color: 'text-success' },
    { label: 'Manual Required', value: report.manual_count ?? 0, color: 'text-manual' },
    { label: 'Approved', value: approvedItems.size, color: 'text-success' },
    { label: 'Rejected', value: rejectedItems.size, color: 'text-error' },
    { label: 'Visuals', value: report.total_worksheets ?? report.visual_count ?? 0, color: 'text-accent-primary' },
  ]

  return (
    <div className="flex flex-col gap-6 max-w-6xl mx-auto w-full">
      <div className="flex items-center justify-between">
        <h2 className="text-xl font-semibold text-text-primary">Migration Report</h2>
        <button
          onClick={handleDownload}
          className="flex items-center gap-2 px-6 py-2.5 bg-accent-primary text-white rounded-lg text-sm font-semibold hover:bg-accent-hover transition-colors shadow-[0_0_20px_rgba(59,130,246,0.4)]">
          <Download className="w-4 h-4" />
          Download Migration Package
        </button>
      </div>

      {/* Stats grid */}
      <div className="grid grid-cols-3 gap-4 lg:grid-cols-6">
        {stats.map((s) => (
          <motion.div key={s.label}
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            className="bg-bg-card border border-border-default rounded-card p-4 flex flex-col gap-1">
            <span className={`text-2xl font-bold ${s.color}`}>{s.value}</span>
            <span className="text-xs text-text-muted">{s.label}</span>
          </motion.div>
        ))}
      </div>

      {/* Chart + manual list */}
      <div className="grid grid-cols-2 gap-6">
        {/* Donut chart */}
        <div className="bg-bg-card border border-border-default rounded-card p-6">
          <h3 className="text-sm font-semibold text-text-primary mb-4">Confidence Distribution</h3>
          {donutData.length > 0 ? (
            <ResponsiveContainer width="100%" height={200}>
              <PieChart>
                <Pie data={donutData} cx="50%" cy="50%" innerRadius={55} outerRadius={85}
                  dataKey="value" paddingAngle={2}>
                  {donutData.map((entry, i) => (
                    <Cell key={entry.name} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip
                  contentStyle={{ background: '#1A2235', border: '1px solid #2A3A52', borderRadius: 8 }}
                  labelStyle={{ color: '#F1F5F9' }}
                />
                <Legend
                  formatter={(value) => <span style={{ color: '#94A3B8', fontSize: 12 }}>{value}</span>}
                />
              </PieChart>
            </ResponsiveContainer>
          ) : (
            <p className="text-text-muted text-sm text-center py-8">No data available</p>
          )}
        </div>

        {/* Manual items list */}
        <div className="bg-bg-card border border-border-default rounded-card p-6">
          <h3 className="text-sm font-semibold text-text-primary mb-4">Manual Review Required</h3>
          <div className="flex flex-col gap-2 max-h-48 overflow-y-auto">
            {(report.manual_items ?? []).length === 0 ? (
              <p className="text-text-muted text-sm">No manual review items — excellent!</p>
            ) : (
              (report.manual_items ?? []).map((item: unknown, i: number) => {
                // item may be a string or an object {name, reason, formula}
                const isObj = item !== null && typeof item === 'object'
                const label = isObj ? (item as any).name ?? '' : String(item)
                const reason = isObj ? (item as any).reason ?? '' : ''
                return (
                  <div key={i} className="flex flex-col gap-0.5 bg-bg-elevated rounded-input px-3 py-2">
                    <div className="flex items-start gap-2 text-xs">
                      <span className="text-manual mt-0.5 flex-shrink-0">●</span>
                      <span className="text-text-secondary font-mono">{label}</span>
                    </div>
                    {reason && (
                      <p className="text-[10px] text-text-muted pl-4 leading-relaxed">{reason}</p>
                    )}
                  </div>
                )
              })
            )}
          </div>
        </div>
      </div>

      {/* V1 coverage note */}
      <div className="flex items-start gap-3 bg-warning/10 border border-warning/30 rounded-card p-4">
        <AlertTriangle className="w-5 h-5 text-warning flex-shrink-0 mt-0.5" />
        <div>
          <p className="text-sm font-semibold text-warning mb-1">V1 Coverage Note</p>
          <p className="text-xs text-text-secondary leading-relaxed">
            {report.v1_coverage_note}
          </p>
        </div>
      </div>

      {/* Full report if available */}
      {report.warnings?.length > 0 && (
        <div className="bg-bg-card border border-border-default rounded-card p-4">
          <h3 className="text-sm font-semibold text-text-primary mb-3">Warnings</h3>
          <div className="flex flex-col gap-1">
            {report.warnings.map((w: string, i: number) => (
              <p key={i} className="text-xs text-warning font-mono">{w}</p>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
