import { create } from 'zustand'
import type { Toast, TranslationResult, ReviewTab } from '../types'

interface MigrationStatus {
  currentStage: number
  stageName: string
  status: string
  totalFormulas: number
  translatedFormulas: number
  manualItems: number
  logMessages: string[]
  errorMessage?: string
}

interface StoreState {
  currentStep: number
  jobId: string | null
  migrationStatus: MigrationStatus
  reviewItems: any[]
  approvedItems: Set<string>
  rejectedItems: Set<string>
  toasts: Toast[]
  activeTab: ReviewTab
  riskModeEnabled: boolean
  searchQuery: string
  report: Record<string, unknown> | null

  setStep: (step: number) => void
  setJobId: (id: string | null) => void
  setMigrationStatus: (status: Partial<MigrationStatus>) => void
  setReviewItems: (items: any[]) => void
  approveItem: (id: string) => void
  rejectItem: (id: string) => void
  addToast: (toast: Omit<Toast, 'id'>) => void
  removeToast: (id: string) => void
  setActiveTab: (tab: ReviewTab) => void
  setRiskMode: (enabled: boolean) => void
  setSearchQuery: (q: string) => void
  setReport: (report: Record<string, unknown>) => void
}

export const useStore = create<StoreState>((set) => ({
  currentStep: 1,
  jobId: null,
  migrationStatus: {
    currentStage: 0,
    stageName: '',
    status: 'pending',
    totalFormulas: 0,
    translatedFormulas: 0,
    manualItems: 0,
    logMessages: [],
  },
  reviewItems: [],
  approvedItems: new Set(),
  rejectedItems: new Set(),
  toasts: [],
  activeTab: 'formulas',
  riskModeEnabled: false,
  searchQuery: '',
  report: null,

  setStep: (step) => set({ currentStep: step }),
  setJobId: (id) => set({ jobId: id }),
  setMigrationStatus: (status) =>
    set((state) => ({ migrationStatus: { ...state.migrationStatus, ...status } })),
  setReviewItems: (items) => set({ reviewItems: items }),
  approveItem: (id) =>
    set((state) => {
      const approved = new Set(state.approvedItems)
      approved.add(id)
      const rejected = new Set(state.rejectedItems)
      rejected.delete(id)
      return { approvedItems: approved, rejectedItems: rejected }
    }),
  rejectItem: (id) =>
    set((state) => {
      const rejected = new Set(state.rejectedItems)
      rejected.add(id)
      const approved = new Set(state.approvedItems)
      approved.delete(id)
      return { approvedItems: approved, rejectedItems: rejected }
    }),
  addToast: (toast) =>
    set((state) => ({
      toasts: [
        ...state.toasts,
        { ...toast, id: Math.random().toString(36).slice(2) },
      ],
    })),
  removeToast: (id) =>
    set((state) => ({ toasts: state.toasts.filter((t) => t.id !== id) })),
  setActiveTab: (tab) => set({ activeTab: tab }),
  setRiskMode: (enabled) => set({ riskModeEnabled: enabled }),
  setSearchQuery: (q) => set({ searchQuery: q }),
  setReport: (report) => set({ report }),
}))
