import React from 'react'
import { motion } from 'framer-motion'
import { BarChart2, Info } from 'lucide-react'
import { VisualMapping } from '../types'

interface VisualCardProps {
  item: VisualMapping
  index: number
}

export const VisualCard: React.FC<VisualCardProps> = ({ item, index }) => {
  const fields = item.field_mappings || {}

  return (
    <motion.div
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: index * 0.04, duration: 0.25 }}
      className="rounded-card border border-border-default bg-bg-card"
      style={{ borderLeftWidth: 4, borderLeftColor: '#3B82F6' }}>
      <div className="flex items-center gap-3 px-4 py-3">
        <BarChart2 className="w-5 h-5 text-accent-primary flex-shrink-0" />
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2">
            <span className="text-sm font-semibold text-text-primary">{item.worksheet_name}</span>
            {item.manual_review_required && (
              <span className="px-1.5 py-0.5 rounded-badge text-xs bg-manual/20 text-manual">
                Manual review
              </span>
            )}
          </div>
          <p className="text-xs text-text-muted mt-0.5">
            {item.tableau_chart_type} → {item.pbi_visual_type}
          </p>
        </div>
        {item.pbi_visual_type === 'tableEx' && (
          <div className="flex items-center gap-1 text-xs text-text-muted">
            <Info className="w-3.5 h-3.5" />
            <span>Crosstab</span>
          </div>
        )}
      </div>

      {Object.keys(fields).length > 0 && (
        <div className="border-t border-border-default px-4 py-3">
          <table className="w-full text-xs">
            <thead>
              <tr className="text-text-muted">
                <th className="text-left pb-2 font-medium w-1/2">Tableau Field</th>
                <th className="text-left pb-2 font-medium w-1/2">Power BI Mapping</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(fields).map(([tableau, pbi]) => (
                <tr key={tableau} className="border-t border-border-subtle">
                  <td className="py-1.5 pr-4 font-mono text-text-secondary">{tableau}</td>
                  <td className="py-1.5 font-mono text-text-primary">{String(pbi)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {item.notes && (
        <div className="border-t border-border-default px-4 py-2">
          <p className="text-xs text-text-muted italic">{item.notes}</p>
        </div>
      )}
    </motion.div>
  )
}
