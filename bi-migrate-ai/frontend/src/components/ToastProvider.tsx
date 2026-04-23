import React, { useEffect } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { CheckCircle, XCircle, AlertTriangle, Info, X } from 'lucide-react'
import { useStore } from '../store/useStore'

const ICONS = {
  success: <CheckCircle className="w-4 h-4 text-success flex-shrink-0" />,
  error: <XCircle className="w-4 h-4 text-error flex-shrink-0" />,
  warning: <AlertTriangle className="w-4 h-4 text-warning flex-shrink-0" />,
  info: <Info className="w-4 h-4 text-accent-primary flex-shrink-0" />,
}

const BORDERS: Record<string, string> = {
  success: 'border-success/40',
  error: 'border-error/40',
  warning: 'border-warning/40',
  info: 'border-accent-primary/40',
}

const AUTO_DISMISS_MS = 4000

export const ToastProvider: React.FC = () => {
  const { toasts, removeToast } = useStore()

  useEffect(() => {
    toasts.forEach((toast) => {
      const timer = setTimeout(() => removeToast(toast.id), AUTO_DISMISS_MS)
      return () => clearTimeout(timer)
    })
  }, [toasts, removeToast])

  return (
    <div className="fixed bottom-6 right-6 z-50 flex flex-col gap-2 items-end pointer-events-none">
      <AnimatePresence>
        {toasts.map((toast) => (
          <motion.div
            key={toast.id}
            initial={{ opacity: 0, x: 64, scale: 0.95 }}
            animate={{ opacity: 1, x: 0, scale: 1 }}
            exit={{ opacity: 0, x: 64, scale: 0.95 }}
            transition={{ type: 'spring', stiffness: 380, damping: 30 }}
            className={`
              pointer-events-auto
              flex items-center gap-3 min-w-[280px] max-w-xs
              bg-bg-elevated border rounded-card px-4 py-3 shadow-xl
              ${BORDERS[toast.type]}
            `}>
            {ICONS[toast.type]}
            <span className="text-sm text-text-primary flex-1">{toast.message}</span>
            <button
              onClick={() => removeToast(toast.id)}
              className="text-text-muted hover:text-text-primary transition-colors ml-1">
              <X className="w-3.5 h-3.5" />
            </button>
          </motion.div>
        ))}
      </AnimatePresence>
    </div>
  )
}
