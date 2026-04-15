import { AnimatePresence, motion } from 'framer-motion'
import { useTheme } from '@/hooks/useTheme'
import { useStore } from '@/store/useStore'
import { Header } from '@/components/Header'
import { UploadStep } from '@/components/UploadStep'
import { ParametersStep } from '@/components/ParametersStep'
import { ResultsDashboard } from '@/components/ResultsDashboard'

const stepVariants = {
  enter: { opacity: 0, y: 12 },
  center: { opacity: 1, y: 0 },
  exit: { opacity: 0, y: -8 },
}

export default function App() {
  useTheme() // syncs data-theme attr on <html>
  const currentStep = useStore((s) => s.currentStep)

  return (
    <div className="min-h-screen bg-[var(--color-bg)] transition-colors duration-200">
      <Header />
      <main className="max-w-7xl mx-auto px-4 py-8">
        <AnimatePresence mode="wait">
          {currentStep === 0 && (
            <motion.div
              key="upload"
              variants={stepVariants}
              initial="enter"
              animate="center"
              exit="exit"
              transition={{ duration: 0.2, ease: 'easeOut' }}
            >
              <UploadStep />
            </motion.div>
          )}
          {currentStep === 1 && (
            <motion.div
              key="params"
              variants={stepVariants}
              initial="enter"
              animate="center"
              exit="exit"
              transition={{ duration: 0.2, ease: 'easeOut' }}
            >
              <ParametersStep />
            </motion.div>
          )}
          {currentStep === 2 && (
            <motion.div
              key="results"
              variants={stepVariants}
              initial="enter"
              animate="center"
              exit="exit"
              transition={{ duration: 0.2, ease: 'easeOut' }}
            >
              <ResultsDashboard />
            </motion.div>
          )}
        </AnimatePresence>
      </main>
    </div>
  )
}
