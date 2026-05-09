'use client'

import { useMemo, useState } from 'react'
import { Chessboard } from 'react-chessboard'
import { Chess } from 'chess.js'
import { motion } from 'framer-motion'
import { RotateCcw, RefreshCw, ZoomIn, Download } from 'lucide-react'
import { useAnalysisStore } from '@/store/analysisStore'
import toast from 'react-hot-toast'

export function BoardViewer() {
  const { result, uploadedImageUrl, reset } = useAnalysisStore()
  const [boardOrientation, setBoardOrientation] = useState<'white' | 'black'>('white')
  const [showOriginal, setShowOriginal] = useState(false)

  const fen = result?.fen
  const bestMoveUci = result?.best_move_uci

  // Parse best move into from/to squares for highlighting
  const moveHighlights = useMemo(() => {
    if (!bestMoveUci) return {}
    const from = bestMoveUci.slice(0, 2)
    const to = bestMoveUci.slice(2, 4)
    return {
      [from]: { background: 'rgba(52, 211, 153, 0.45)', borderRadius: '4px' },
      [to]: { background: 'rgba(52, 211, 153, 0.7)', borderRadius: '4px' },
    }
  }, [bestMoveUci])

  // Validate FEN
  const validFen = useMemo(() => {
    if (!fen) return null
    try {
      new Chess(fen)
      return fen
    } catch {
      return null
    }
  }, [fen])

  const handleFlipBoard = () => {
    setBoardOrientation((o) => (o === 'white' ? 'black' : 'white'))
  }

  const handleCopyFen = () => {
    if (fen) {
      navigator.clipboard.writeText(fen)
      toast.success('FEN copied to clipboard')
    }
  }

  const handleExportPgn = () => {
    if (!fen) return
    const chess = new Chess(fen)
    const blob = new Blob([chess.pgn()], { type: 'text/plain' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = 'position.pgn'
    a.click()
    URL.revokeObjectURL(url)
  }

  const boardSize = 'min(480px, calc(100vw - 2rem))'

  return (
    <div className="flex flex-col gap-3">
      {/* Toggle: board vs original image */}
      {uploadedImageUrl && (
        <div className="flex items-center gap-2 justify-center">
          <button
            onClick={() => setShowOriginal(false)}
            className={`px-3 py-1.5 rounded-md text-xs font-medium transition-all ${
              !showOriginal ? 'bg-gray-700 text-white' : 'text-gray-400 hover:text-gray-200'
            }`}
          >
            ♟ Board
          </button>
          <button
            onClick={() => setShowOriginal(true)}
            className={`px-3 py-1.5 rounded-md text-xs font-medium transition-all ${
              showOriginal ? 'bg-gray-700 text-white' : 'text-gray-400 hover:text-gray-200'
            }`}
          >
            📸 Original
          </button>
        </div>
      )}

      {/* Main display */}
      <motion.div
        layout
        className="relative rounded-xl overflow-hidden shadow-2xl border border-gray-800"
        style={{ width: boardSize, height: boardSize }}
      >
        {showOriginal && uploadedImageUrl ? (
          <img
            src={uploadedImageUrl}
            alt="Original uploaded board"
            className="w-full h-full object-contain bg-gray-900"
          />
        ) : validFen ? (
          <Chessboard
            position={validFen}
            boardOrientation={boardOrientation}
            customSquareStyles={moveHighlights}
            areArrowsAllowed={false}
            customBoardStyle={{
              borderRadius: '0',
              boxShadow: 'none',
            }}
            customDarkSquareStyle={{ backgroundColor: '#4a7c59' }}
            customLightSquareStyle={{ backgroundColor: '#d4e8c2' }}
          />
        ) : (
          <div className="w-full h-full bg-gray-900 flex flex-col items-center justify-center gap-3 text-gray-500">
            <span className="text-4xl">♟</span>
            <p className="text-sm">Board visualization unavailable</p>
            {result?.error_message && (
              <p className="text-xs text-red-400 max-w-xs text-center px-4">{result.error_message}</p>
            )}
          </div>
        )}

        {/* Best move arrow overlay label */}
        {!showOriginal && result?.best_move_san && (
          <motion.div
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            className="absolute top-2 left-2 bg-gray-900/90 backdrop-blur-sm rounded-lg px-3 py-1.5 border border-emerald-500/40"
          >
            <div className="flex items-center gap-2">
              <span className="text-emerald-400 text-xs font-medium uppercase tracking-wide">Best move</span>
              <span className="text-white font-mono font-bold">{result.best_move_san}</span>
            </div>
          </motion.div>
        )}
      </motion.div>

      {/* Toolbar */}
      <div className="flex items-center gap-2 justify-center">
        <ToolbarButton onClick={handleFlipBoard} title="Flip board">
          <RotateCcw size={14} />
          <span>Flip</span>
        </ToolbarButton>

        {fen && (
          <ToolbarButton onClick={handleCopyFen} title="Copy FEN">
            <span className="font-mono text-xs">FEN</span>
          </ToolbarButton>
        )}

        {fen && (
          <ToolbarButton onClick={handleExportPgn} title="Export PGN">
            <Download size={14} />
            <span>PGN</span>
          </ToolbarButton>
        )}

        <ToolbarButton onClick={reset} title="Analyze a new image" className="ml-2 text-gray-500 hover:text-gray-300">
          <RefreshCw size={14} />
          <span>New</span>
        </ToolbarButton>
      </div>

      {/* FEN display */}
      {fen && (
        <div className="bg-gray-900 border border-gray-800 rounded-lg px-3 py-2 max-w-[480px]">
          <p className="text-xs text-gray-500 mb-1 uppercase tracking-wide font-medium">FEN</p>
          <p className="text-xs font-mono text-gray-300 break-all leading-relaxed">{fen}</p>
        </div>
      )}
    </div>
  )
}

function ToolbarButton({
  children,
  onClick,
  title,
  className = '',
}: {
  children: React.ReactNode
  onClick: () => void
  title?: string
  className?: string
}) {
  return (
    <button
      onClick={onClick}
      title={title}
      className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium
        bg-gray-900 border border-gray-700 text-gray-300 hover:text-white hover:border-gray-500
        transition-all ${className}`}
    >
      {children}
    </button>
  )
}
