import React, { useState, useCallback } from 'react'
import { useDropzone } from 'react-dropzone'
import { motion, AnimatePresence } from 'framer-motion'
import { Upload, X, ArrowRight, CheckCircle, ChevronDown, ChevronUp } from 'lucide-react'
import { useMigration } from '../hooks/useMigration'

export const FileUpload: React.FC = () => {
  const [file, setFile] = useState<File | null>(null)
  const [showAdvanced, setShowAdvanced] = useState(false)
  const { mutate, isLoading } = useMigration()

  const onDrop = useCallback((accepted: File[]) => {
    if (accepted[0]) setFile(accepted[0])
  }, [])

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: { 'application/octet-stream': ['.twb', '.twbx'] },
    maxFiles: 1,
  })

  const handleMigrate = () => {
    if (file) mutate(file)
  }

  const formatSize = (bytes: number) =>
    bytes < 1024 * 1024
      ? `${(bytes / 1024).toFixed(1)} KB`
      : `${(bytes / 1024 / 1024).toFixed(1)} MB`

  return (
    <div className="flex gap-8 max-w-6xl mx-auto w-full">
      {/* Left main area */}
      <div className="flex-1 flex flex-col gap-6">
        <div>
          <h1 className="text-3xl font-bold text-text-primary leading-tight">
            Migrate Tableau to Power BI
          </h1>
          <p className="mt-2 text-text-secondary text-base max-w-lg">
            Upload your .twb or .twbx workbook and receive a Power BI migration package (.bim model + DAX measures + visual layout) ready to import into Power BI Desktop — no AI API required.
          </p>
        </div>

        {/* Drop zone */}
        <div
          {...getRootProps()}
          className={`
            relative w-full h-64 rounded-card border-2 border-dashed cursor-pointer
            flex flex-col items-center justify-center gap-3
            transition-all duration-200
            ${isDragActive
              ? 'border-accent-primary bg-accent-primary/10 animate-pulse-glow'
              : 'border-border-default bg-bg-card hover:border-accent-primary hover:bg-bg-elevated'
            }
          `}>
          <input {...getInputProps()} />

          <AnimatePresence mode="wait">
            {file ? (
              <motion.div
                key="file"
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -8 }}
                className="flex flex-col items-center gap-2">
                <CheckCircle className="w-10 h-10 text-success" />
                <p className="font-mono text-sm text-text-primary">{file.name}</p>
                <p className="text-xs text-text-muted">{formatSize(file.size)}</p>
                <button
                  onClick={(e) => { e.stopPropagation(); setFile(null) }}
                  className="flex items-center gap-1 text-xs text-error hover:text-red-400 transition-colors mt-1">
                  <X className="w-3 h-3" /> Remove
                </button>
              </motion.div>
            ) : (
              <motion.div
                key="empty"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                className="flex flex-col items-center gap-2 text-center px-8">
                <Upload className="w-12 h-12 text-accent-primary" />
                <p className="text-text-primary font-medium">Drag and drop your Tableau workbook here</p>
                <p className="text-text-muted text-sm">or click to browse</p>
                <p className="text-text-muted text-xs mt-1">Supported: .twb and .twbx</p>
              </motion.div>
            )}
          </AnimatePresence>
        </div>

        {/* Advanced options */}
        <div className="bg-bg-card border border-border-subtle rounded-card overflow-hidden">
          <button
            onClick={() => setShowAdvanced(!showAdvanced)}
            className="w-full flex items-center justify-between px-4 py-3 text-sm text-text-secondary hover:text-text-primary transition-colors">
            <span>Advanced Options</span>
            {showAdvanced ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
          </button>
          {showAdvanced && (
            <div className="px-4 pb-4 flex flex-col gap-3 border-t border-border-subtle">
              <div className="flex items-center gap-4 mt-3">
                <label className="text-xs text-text-muted w-32">Execution Mode</label>
                <div className="flex gap-2">
                  {['Fast', 'Safe'].map((m) => (
                    <button key={m}
                      className="px-3 py-1 rounded-badge text-xs border border-border-default text-text-secondary hover:border-accent-primary hover:text-accent-primary transition-colors">
                      {m}
                    </button>
                  ))}
                </div>
              </div>
              <div className="flex items-center gap-4">
                <label className="text-xs text-text-muted w-32">Datasource Name</label>
                <input
                  type="text"
                  placeholder="Override datasource name..."
                  className="flex-1 bg-bg-elevated border border-border-default rounded-input px-3 py-1.5 text-xs text-text-primary placeholder-text-muted outline-none focus:border-accent-primary transition-colors"
                />
              </div>
            </div>
          )}
        </div>

        {/* CTA */}
        <div className="flex flex-col items-start gap-3">
          <button
            disabled={!file || isLoading}
            onClick={handleMigrate}
            className={`
              flex items-center gap-2 px-8 py-3 rounded-lg font-semibold text-white text-sm
              transition-all duration-200
              ${file && !isLoading
                ? 'bg-accent-primary hover:bg-accent-hover shadow-[0_0_20px_rgba(59,130,246,0.4)] hover:shadow-[0_0_28px_rgba(59,130,246,0.5)]'
                : 'bg-bg-elevated text-text-muted cursor-not-allowed'
              }
            `}>
            {isLoading ? (
              <>
                <svg className="animate-spin w-4 h-4" viewBox="0 0 24 24" fill="none">
                  <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                  <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
                </svg>
                Processing...
              </>
            ) : (
              <>
                Migrate to Power BI
                <ArrowRight className="w-4 h-4" />
              </>
            )}
          </button>
          <p className="text-xs text-text-muted">
            Processed entirely on your server — no data sent to external AI services.
          </p>
        </div>
      </div>

      {/* Right info panel */}
      <div className="w-72 flex flex-col gap-4">
        <div className="bg-bg-card border border-border-default rounded-card p-4">
          <h3 className="text-sm font-semibold text-text-primary mb-3">What V1 migrates</h3>
          <ul className="flex flex-col gap-2">
            {[
              'Calculated fields (SUM, AVG, MIN, MAX, IF, DATE, arithmetic)',
              'Visual types and encodings',
              'Filters to slicers',
              'Dashboard layouts',
              'Colors and fonts',
              'Data connections',
            ].map((item) => (
              <li key={item} className="flex items-start gap-2 text-xs text-text-secondary">
                <span className="text-success mt-0.5 flex-shrink-0">✓</span>
                {item}
              </li>
            ))}
          </ul>
        </div>

        <div className="bg-bg-card border border-border-default rounded-card p-4">
          <h3 className="text-sm font-semibold text-text-primary mb-3">Needs manual review after V1</h3>
          <ul className="flex flex-col gap-2">
            {[
              'LOD expressions',
              'Table calculations',
              'RANK / WINDOW functions',
            ].map((item) => (
              <li key={item} className="flex items-start gap-2 text-xs text-text-secondary">
                <span className="text-manual mt-0.5 flex-shrink-0">●</span>
                {item}
              </li>
            ))}
          </ul>
          <p className="text-xs text-text-muted mt-3">
            These will be flagged as placeholders in the migration package.
          </p>
        </div>
      </div>
    </div>
  )
}
