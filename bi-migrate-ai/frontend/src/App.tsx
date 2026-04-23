import React, { useEffect } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { TopBar } from './components/TopBar'
import { Sidebar } from './components/Sidebar'
import { FileUpload } from './components/FileUpload'
import { PipelineProgress } from './components/PipelineProgress'
import { ReviewQueue } from './components/ReviewQueue'
import { FinalReport } from './components/FinalReport'
import { ToastProvider } from './components/ToastProvider'
import { useStore } from './store/useStore'
import { getReviewItems } from './api/client'

const STEP_LABELS = ['', 'Upload', 'Processing', 'Review', 'Export']

const pageVariants = {
  initial: { opacity: 0, y: 24 },
  animate: { opacity: 1, y: 0 },
  exit: { opacity: 0, y: -16 },
}

export default function App() {
  const { currentStep, jobId, setReviewItems, setStep } = useStore()

  // Load review items when user reaches step 3
  useEffect(() => {
    if (currentStep === 3 && jobId) {
      getReviewItems(jobId).then((data) => {
        setReviewItems(data.items || [])
      }).catch(() => {})
    }
  }, [currentStep, jobId, setReviewItems])

  return (
    <div className="min-h-screen bg-bg-primary text-text-primary flex flex-col" style={{ fontFamily: 'Inter, sans-serif' }}>
      <TopBar />
      <div className="flex flex-1 overflow-hidden" style={{ paddingTop: 56 }}>
        <Sidebar />
        <main className="flex-1 ml-60 overflow-y-auto">
          <div className="min-h-full p-8 flex items-start justify-center">
            <AnimatePresence mode="wait">
              {currentStep === 1 && (
                <motion.div key="upload" className="w-full" {...pageVariants} transition={{ duration: 0.25 }}>
                  <FileUpload />
                </motion.div>
              )}
              {currentStep === 2 && (
                <motion.div key="progress" className="w-full" {...pageVariants} transition={{ duration: 0.25 }}>
                  <PipelineProgress />
                </motion.div>
              )}
              {currentStep === 3 && (
                <motion.div key="review" className="w-full" {...pageVariants} transition={{ duration: 0.25 }}>
                  <ReviewQueue />
                </motion.div>
              )}
              {currentStep === 4 && (
                <motion.div key="report" className="w-full" {...pageVariants} transition={{ duration: 0.25 }}>
                  <FinalReport />
                </motion.div>
              )}
            </AnimatePresence>
          </div>
        </main>
      </div>
      <ToastProvider />
    </div>
  )
}
