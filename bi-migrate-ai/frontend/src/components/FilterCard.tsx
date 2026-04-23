import React from 'react'
import { motion } from 'framer-motion'
import { Filter } from 'lucide-react'
import { FilterMapping } from '../types'

interface FilterCardProps {
  item: FilterMapping
  index: number
}

export const FilterCard: React.FC<FilterCardProps> = ({ item, index }) => {
  return (
    <motion.div
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: index * 0.04, duration: 0.25 }}
      className="rounded-card border border-border-default bg-bg-card overflow-hidden"
      style={{ borderLeftWidth: 4, borderLeftColor: '#F59E0B' }}>
      <div className="flex items-center gap-3 px-4 py-3">
        <Filter className="w-5 h-5 text-warning flex-shrink-0" />
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2">
            <span className="text-sm font-semibold text-text-primary">{item.field_name}</span>
            <span className="px-1.5 py-0.5 rounded-badge text-xs bg-bg-elevated text-text-muted">
              {item.pbi_slicer_type?.replace('_', ' ') ?? 'filter'}
            </span>
          </div>
          <p className="text-xs text-text-muted mt-0.5">
            {item.tableau_filter_type} → {item.pbi_slicer_type}
            {item.worksheet_name ? ` (${item.worksheet_name})` : ''}
          </p>
        </div>
      </div>

      {item.notes && (
        <div className="border-t border-border-default px-4 py-2">
          <p className="text-xs text-text-muted italic">{item.notes}</p>
        </div>
      )}
    </motion.div>
  )
}
