'use client'

import { useMemo } from 'react'
import { motion } from 'framer-motion'

interface EvalBarProps {
  evalCp: number | null
  evalMate: number | null
  turn: 'w' | 'b'
  horizontal?: boolean
}

const MAX_CP = 1000 // centipawns at which bar is fully one-sided

function cpToPercent(cp: number): number {
  // Sigmoid mapping: 50% = equal, 0% = black winning, 100% = white winning
  const clamped = Math.max(-MAX_CP, Math.min(MAX_CP, cp))
  return 50 + (clamped / MAX_CP) * 50
}

function formatEval(cp: number | null, mate: number | null, turn: 'w' | 'b'): string {
  if (mate !== null) {
    const sign = mate > 0 ? '+' : ''
    return `M${sign}${mate}`
  }
  if (cp === null) return '0.00'
  const pawns = cp / 100
  const sign = pawns > 0 ? '+' : ''
  return `${sign}${pawns.toFixed(2)}`
}

export function EvalBar({ evalCp, evalMate, turn, horizontal = false }: EvalBarProps) {
  // Normalise eval to white's perspective
  const normalizedCp = useMemo(() => {
    if (evalMate !== null) {
      // Forced mate — show fully one-sided
      return evalMate > 0 ? (turn === 'w' ? MAX_CP : -MAX_CP) : (turn === 'w' ? -MAX_CP : MAX_CP)
    }
    if (evalCp === null) return 0
    // Stockfish eval is from side-to-move perspective → convert to white perspective
    return turn === 'w' ? evalCp : -evalCp
  }, [evalCp, evalMate, turn])

  const whitePercent = useMemo(() => cpToPercent(normalizedCp), [normalizedCp])
  const evalLabel = formatEval(evalCp, evalMate, turn)
  const advantage = normalizedCp > 0 ? 'white' : normalizedCp < 0 ? 'black' : 'equal'

  if (horizontal) {
    return (
      <div className="flex flex-col gap-1.5 w-full">
        <div className="flex justify-between text-xs font-mono">
          <span className={advantage === 'black' ? 'text-white font-bold' : 'text-gray-500'}>
            ⬛ {advantage === 'black' ? evalLabel : ''}
          </span>
          <span className={advantage === 'white' ? 'text-white font-bold' : 'text-gray-500'}>
            {advantage === 'white' ? evalLabel : ''} ⬜
          </span>
        </div>
        <div className="relative h-4 rounded-full overflow-hidden bg-gray-800 border border-gray-700">
          {/* Black side (left) */}
          <div className="absolute inset-0 bg-gray-900 rounded-full" />
          {/* White side (right portion) */}
          <motion.div
            className="absolute right-0 top-0 h-full bg-gray-100 rounded-r-full"
            animate={{ width: `${whitePercent}%` }}
            transition={{ duration: 0.6, ease: 'easeOut' }}
          />
          {/* Center line */}
          <div className="absolute left-1/2 top-0 h-full w-px bg-gray-600 opacity-40" />
        </div>
        {advantage === 'equal' && (
          <p className="text-center text-xs text-gray-500 font-mono">0.00</p>
        )}
      </div>
    )
  }

  // Vertical bar
  return (
    <div className="flex flex-col items-center gap-2">
      {/* Score label */}
      <div className={`text-xs font-mono font-bold px-2 py-1 rounded ${
        advantage === 'white' ? 'text-gray-900 bg-gray-100' :
        advantage === 'black' ? 'text-gray-100 bg-gray-800 border border-gray-600' :
        'text-gray-400 bg-gray-900 border border-gray-700'
      }`}>
        {evalLabel}
      </div>

      {/* Bar */}
      <div
        className="relative w-6 rounded-full overflow-hidden bg-gray-900 border border-gray-700"
        style={{ height: 'var(--board-size, 480px)' }}
      >
        {/* Black portion — top */}
        <div className="absolute inset-0 bg-gray-900" />

        {/* White portion — bottom, grows upward */}
        <motion.div
          className="absolute bottom-0 left-0 right-0 bg-gray-100 rounded-b-full"
          animate={{ height: `${whitePercent}%` }}
          transition={{ duration: 0.6, ease: 'easeOut' }}
        />

        {/* Center divider */}
        <div className="absolute left-0 right-0 top-1/2 h-px bg-gray-600 opacity-50" />

        {/* Advantage pip */}
        <motion.div
          className={`absolute left-1/2 -translate-x-1/2 w-2 h-2 rounded-full ${
            advantage === 'white' ? 'bg-emerald-400' :
            advantage === 'black' ? 'bg-red-400' : 'bg-gray-500'
          }`}
          animate={{ bottom: `${whitePercent}%` }}
          transition={{ duration: 0.6, ease: 'easeOut' }}
          style={{ transform: 'translateX(-50%) translateY(50%)' }}
        />
      </div>

      {/* Side labels */}
      <div className="flex flex-col gap-1 items-center text-xs text-gray-600">
        <span>⬛</span>
        <span>⬜</span>
      </div>
    </div>
  )
}
