'use client'

import { UploadZone } from '@/components/upload/UploadZone'
import { BoardViewer } from '@/components/board/BoardViewer'
import { AnalysisPanel } from '@/components/analysis/AnalysisPanel'
import { EvalBar } from '@/components/analysis/EvalBar'
import { Header } from '@/components/ui/Header'
import { useAnalysisStore } from '@/store/analysisStore'
import { motion, AnimatePresence } from 'framer-motion'

export default function HomePage() {
  const { result, isUploading, isPolling, uploadedImageUrl } = useAnalysisStore()
  const hasResult = !!result
  const isProcessing = isUploading || isPolling

  return (
    <div className="min-h-screen flex flex-col bg-gray-950">
      <Header />

      <main className="flex-1 container mx-auto px-4 py-6 max-w-7xl">
        <AnimatePresence mode="wait">
          {!hasResult && !isProcessing ? (
            <motion.div
              key="upload"
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -20 }}
              className="flex flex-col items-center justify-center min-h-[70vh] gap-8"
            >
              <div className="text-center">
                <h1 className="text-4xl font-bold text-white mb-3 tracking-tight">
                  Chess Vision <span className="text-emerald-400">AI</span>
                </h1>
                <p className="text-gray-400 text-lg max-w-lg">
                  Drop a screenshot or photo of any chessboard — digital or real-world — and get instant AI analysis.
                </p>
              </div>
              <UploadZone />
            </motion.div>
          ) : (
            <motion.div
              key="analysis"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              className="grid grid-cols-1 xl:grid-cols-[auto_1fr_340px] gap-6 items-start"
            >
              {/* Eval bar — left column on xl */}
              <div className="hidden xl:flex justify-center">
                <EvalBar
                  evalCp={result?.evaluation_cp ?? null}
                  evalMate={result?.evaluation_mate ?? null}
                  turn={result?.turn ?? 'w'}
                />
              </div>

              {/* Board — center */}
              <div className="flex flex-col gap-4 items-center">
                <BoardViewer />
                {/* Mobile eval bar */}
                <div className="xl:hidden w-full max-w-[480px]">
                  <EvalBar
                    evalCp={result?.evaluation_cp ?? null}
                    evalMate={result?.evaluation_mate ?? null}
                    turn={result?.turn ?? 'w'}
                    horizontal
                  />
                </div>
              </div>

              {/* Analysis panel — right */}
              <AnalysisPanel />
            </motion.div>
          )}
        </AnimatePresence>

        {/* Processing overlay */}
        <AnimatePresence>
          {isProcessing && (
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="fixed inset-0 bg-gray-950/80 backdrop-blur-sm flex flex-col items-center justify-center z-50"
            >
              <ProcessingIndicator imageUrl={uploadedImageUrl} />
            </motion.div>
          )}
        </AnimatePresence>
      </main>
    </div>
  )
}

function ProcessingIndicator({ imageUrl }: { imageUrl: string | null }) {
  const { progress, isUploading, isPolling } = useAnalysisStore()

  const stages = [
    { label: 'Uploading image', done: progress > 20, active: isUploading },
    { label: 'Detecting board', done: progress > 40, active: isPolling && progress <= 40 },
    { label: 'Recognizing pieces', done: progress > 65, active: isPolling && progress > 40 && progress <= 65 },
    { label: 'Building FEN', done: progress > 80, active: isPolling && progress > 65 && progress <= 80 },
    { label: 'Stockfish analysis', done: progress >= 100, active: isPolling && progress > 80 },
  ]

  return (
    <div className="flex flex-col items-center gap-8 p-8">
      {imageUrl && (
        <div className="relative w-48 h-48 rounded-xl overflow-hidden border border-gray-700">
          <img src={imageUrl} alt="Uploaded board" className="w-full h-full object-cover opacity-60" />
          <div className="absolute inset-0 flex items-center justify-center">
            <div className="w-12 h-12 border-4 border-emerald-400 border-t-transparent rounded-full animate-spin" />
          </div>
        </div>
      )}

      <div className="flex flex-col gap-3 w-72">
        {stages.map((stage, i) => (
          <div key={i} className="flex items-center gap-3">
            <div className={`w-5 h-5 rounded-full flex items-center justify-center flex-shrink-0 transition-colors duration-500 ${
              stage.done ? 'bg-emerald-500' : stage.active ? 'bg-emerald-400/60 animate-pulse' : 'bg-gray-700'
            }`}>
              {stage.done && (
                <svg className="w-3 h-3 text-white" viewBox="0 0 12 12" fill="none">
                  <path d="M2 6l3 3 5-5" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"/>
                </svg>
              )}
            </div>
            <span className={`text-sm transition-colors duration-500 ${
              stage.done ? 'text-gray-400 line-through' : stage.active ? 'text-white font-medium' : 'text-gray-600'
            }`}>
              {stage.label}
            </span>
          </div>
        ))}
      </div>

      {/* Progress bar */}
      <div className="w-72 h-1.5 bg-gray-800 rounded-full overflow-hidden">
        <motion.div
          className="h-full bg-gradient-to-r from-emerald-500 to-emerald-400 rounded-full"
          animate={{ width: `${progress}%` }}
          transition={{ duration: 0.5, ease: 'easeOut' }}
        />
      </div>
    </div>
  )
}
