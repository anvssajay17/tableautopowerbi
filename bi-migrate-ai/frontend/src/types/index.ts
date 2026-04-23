export interface MigrateResponse {
  job_id: string
  status: string
  filename: string
}

export interface StatusResponse {
  id: string
  filename: string
  status: 'pending' | 'running' | 'completed' | 'failed'
  current_stage: number
  stage_name: string
  total_formulas: number
  translated_formulas: number
  manual_items: number
  output_path?: string
  error_message?: string
  created_at: string
  updated_at: string
}

export interface ValidatorWarning {
  rule_version: string
  message: string
  severity: 'info' | 'warning' | 'error'
}

export interface ConfidenceBreakdown {
  complexity_signal: number
  pattern_match_signal: number
  source_signal: number
  total: number
}

export interface TranslationResult {
  id: string
  item_type: 'formula'
  field_name: string
  tableau_formula: string
  dax_formula: string
  confidence_label: string
  confidence_score: number
  confidence_band: 'HIGH' | 'MEDIUM' | 'REVIEW' | 'MANUAL'
  confidence_breakdown: ConfidenceBreakdown
  translation_source: 'rule_engine' | 'seed_memory' | 'placeholder'
  warnings: string[]
  explanation: string
  needs_manual_review: boolean
  bucket: string
}

export interface VisualMapping {
  id?: string
  item_type: 'visual'
  worksheet_name: string
  tableau_chart_type: string
  pbi_visual_type: string
  confidence: string
  manual_review_required?: boolean
  notes?: string
  field_mappings?: Record<string, unknown>
}

export interface FilterMapping {
  id?: string
  item_type: 'filter'
  field_name: string
  worksheet_name?: string
  tableau_filter_type: string
  pbi_slicer_type?: string
  pbi_filter_type?: string
  confidence: string
  notes?: string
}

export interface MigrationReport {
  job_id: string
  filename: string
  generated_at: string
  total_worksheets: number
  total_dashboards: number
  total_calculated_fields: number
  translated_count: number
  manual_count: number
  high_confidence_count: number
  medium_confidence_count: number
  review_count: number
  translation_source_breakdown: Record<string, number>
  visual_mapping_summary: Array<{
    worksheet: string
    pbi_type: string
    confidence: string
    notes: string[]
  }>
  manual_items: Array<{ name: string; reason: string; formula?: string }>
  parse_warnings: string[]
  approved_translations: Array<{
    reproducibility_id: string
    dax_formula: string
    confidence_label: string
    source: string
  }>
  v1_coverage_note: string
}

export interface Toast {
  id: string
  type: 'success' | 'error' | 'warning' | 'info'
  message: string
}

export type ReviewTab = 'formulas' | 'visuals' | 'filters'
