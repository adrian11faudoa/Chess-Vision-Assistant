'use client'

import { useState } from 'react'
import { useAnalysisStore } from '@/store/analysisStore'
import { Monitor, Github, RefreshCw } from 'lucide-react'
import { LiveMonitorModal } from '@/components/analysis/LiveMonitorModal'

export function Header() {
  const { result, reset } = useAnalysisStore()
  const [showLive, setShowLive] = useState(false)

  return (
    <>
      <header className="border-b border-gray-800 bg-gray-950/80 backdrop-blur-sm sticky top-0 z-40">
        <div className="container mx-auto px-4 max-w-7xl h-14 flex items-center justify-between">
          {/* Logo */}
          <div className="flex items-center gap-2.5 cursor-pointer" onClick={reset}>
            <div className="w-8 h-8 bg-emerald-500/20 rounded-lg flex items-center justify-center">
              <span className="text-lg">♟</span>
            </div>
            <span className="font-bold text-white tracking-tight">
              Chess<span className="text-emerald-400">Vision</span>
            </span>
            <span className="text-xs text-gray-600 hidden sm:inline">AI</span>
          </div>

          {/* Actions */}
          <div className="flex items-center gap-2">
            {result && (
              <button
                onClick={reset}
                className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium text-gray-400 hover:text-white hover:bg-gray-800 transition-colors border border-transparent hover:border-gray-700"
              >
                <RefreshCw size={13} />
                <span className="hidden sm:inline">New analysis</span>
              </button>
            )}
            <button
              onClick={() => setShowLive(true)}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium text-gray-400 hover:text-emerald-400 hover:bg-emerald-400/10 transition-colors border border-transparent hover:border-emerald-400/20"
            >
              <Monitor size={13} />
              <span className="hidden sm:inline">Live Monitor</span>
            </button>
            <a
              href="https://github.com"
              target="_blank"
              rel="noopener noreferrer"
              className="p-2 rounded-lg text-gray-600 hover:text-gray-300 hover:bg-gray-800 transition-colors"
            >
              <Github size={16} />
            </a>
          </div>
        </div>
      </header>

      {showLive && <LiveMonitorModal onClose={() => setShowLive(false)} />}
    </>
  )
}
