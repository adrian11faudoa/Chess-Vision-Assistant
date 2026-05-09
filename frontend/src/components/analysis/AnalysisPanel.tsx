'use client'

import { useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { ChevronDown, ChevronRight, Zap, AlertTriangle, Eye, Info, Clock } from 'lucide-react'
import { useAnalysisStore } from '@/store/analysisStore'
import type { CandidateMove, Threat, PieceDetection } from '@/types/api'

type Tab = 'moves' | 'threats' | 'detections' | 'info'

export function AnalysisPanel() {
  const { result } = useAnalysisStore()
  const [activeTab, setActiveTab] = useState<Tab>('moves')

  if (!result) return null

  const tabs: { id: Tab; label: string; icon: React.ReactNode; count?: number }[] = [
    { id: 'moves', label: 'Moves', icon: <Zap size={13} />, count: result.candidate_moves?.length },
    { id: 'threats', label: 'Threats', icon: <AlertTriangle size={13} />, count: result.threats?.length },
    { id: 'detections', label: 'Pieces', icon: <Eye size={13} />, count: result.detections?.filter(d => !d.piece_type.startsWith('empty')).length },
    { id: 'info', label: 'Info', icon: <Info size={13} /> },
  ]

  return (
    <div className="flex flex-col gap-4 w-full max-w-sm xl:max-w-none">
      {/* Best move hero card */}
      {result.best_move_san && (
        <BestMoveCard result={result} />
      )}

      {/* Tabs */}
      <div className="bg-gray-900 rounded-xl border border-gray-800 overflow-hidden">
        <div className="flex border-b border-gray-800">
          {tabs.map(tab => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`flex-1 flex items-center justify-center gap-1.5 px-2 py-3 text-xs font-medium transition-colors ${
                activeTab === tab.id
                  ? 'text-emerald-400 border-b-2 border-emerald-400 -mb-px bg-emerald-400/5'
                  : 'text-gray-500 hover:text-gray-300'
              }`}
            >
              {tab.icon}
              <span className="hidden sm:inline">{tab.label}</span>
              {tab.count !== undefined && tab.count > 0 && (
                <span className={`text-xs px-1.5 py-0.5 rounded-full ${
                  activeTab === tab.id ? 'bg-emerald-400/20 text-emerald-400' : 'bg-gray-800 text-gray-500'
                }`}>
                  {tab.count}
                </span>
              )}
            </button>
          ))}
        </div>

        <div className="p-4 min-h-[200px]">
          <AnimatePresence mode="wait">
            <motion.div
              key={activeTab}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.15 }}
            >
              {activeTab === 'moves' && <CandidatesTab moves={result.candidate_moves ?? []} />}
              {activeTab === 'threats' && <ThreatsTab threats={result.threats ?? []} />}
              {activeTab === 'detections' && <DetectionsTab detections={result.detections ?? []} />}
              {activeTab === 'info' && <InfoTab result={result} />}
            </motion.div>
          </AnimatePresence>
        </div>
      </div>
    </div>
  )
}

// ── Best Move Hero ─────────────────────────────────────────────────────────

function BestMoveCard({ result }: { result: any }) {
  const evalCp = result.evaluation_cp
  const evalMate = result.evaluation_mate
  const isWhiteAhead = evalCp !== null ? evalCp > 0 : null

  const evalDisplay = evalMate !== null
    ? `Mate in ${Math.abs(evalMate)}`
    : evalCp !== null
    ? `${evalCp > 0 ? '+' : ''}${(evalCp / 100).toFixed(2)}`
    : null

  return (
    <div className="bg-gradient-to-br from-emerald-900/40 to-gray-900 border border-emerald-500/30 rounded-xl p-4">
      <div className="flex items-center justify-between mb-3">
        <span className="text-xs text-emerald-400 font-medium uppercase tracking-wide flex items-center gap-1.5">
          <Zap size={12} />
          Best Move
        </span>
        {result.depth_reached && (
          <span className="text-xs text-gray-500">depth {result.depth_reached}</span>
        )}
      </div>

      <div className="flex items-end gap-4">
        <div>
          <span className="text-4xl font-bold text-white tracking-tight font-mono">
            {result.best_move_san}
          </span>
          {result.best_move_uci && result.best_move_uci !== result.best_move_san && (
            <p className="text-xs text-gray-600 font-mono mt-0.5">{result.best_move_uci}</p>
          )}
        </div>

        {evalDisplay && (
          <div className={`ml-auto text-right`}>
            <p className={`text-2xl font-bold font-mono ${
              evalMate !== null ? 'text-yellow-400' :
              isWhiteAhead ? 'text-gray-100' : 'text-gray-400'
            }`}>
              {evalDisplay}
            </p>
            <p className="text-xs text-gray-500">
              {evalMate !== null ? 'forced' : 'evaluation'}
            </p>
          </div>
        )}
      </div>

      {/* PV preview */}
      {result.candidate_moves?.[0]?.pv_san?.length > 0 && (
        <div className="mt-3 pt-3 border-t border-gray-700/50">
          <p className="text-xs text-gray-500 mb-1">Principal variation:</p>
          <p className="text-xs font-mono text-gray-400 leading-relaxed">
            {result.candidate_moves[0].pv_san.slice(0, 6).join(' ')}
          </p>
        </div>
      )}
    </div>
  )
}

// ── Candidates Tab ─────────────────────────────────────────────────────────

function CandidatesTab({ moves }: { moves: CandidateMove[] }) {
  const [expanded, setExpanded] = useState<number | null>(0)

  if (!moves.length) {
    return <EmptyState message="No candidate moves available." />
  }

  return (
    <div className="flex flex-col gap-2">
      {moves.map((move, i) => {
        const isExpanded = expanded === i
        const evalCp = move.evaluation_cp
        const evalMate = move.evaluation_mate
        const evalDisplay = evalMate !== null
          ? `M${evalMate > 0 ? '+' : ''}${evalMate}`
          : evalCp !== null
          ? `${evalCp > 0 ? '+' : ''}${(evalCp / 100).toFixed(2)}`
          : '—'

        const evalColor = evalMate !== null ? 'text-yellow-400'
          : evalCp === null ? 'text-gray-500'
          : evalCp > 50 ? 'text-emerald-400'
          : evalCp < -50 ? 'text-red-400'
          : 'text-gray-300'

        return (
          <div
            key={i}
            className={`rounded-lg border transition-colors cursor-pointer ${
              i === 0 ? 'border-emerald-500/40 bg-emerald-400/5' : 'border-gray-800 bg-gray-800/30 hover:border-gray-600'
            }`}
          >
            <button
              onClick={() => setExpanded(isExpanded ? null : i)}
              className="w-full flex items-center gap-3 px-3 py-2.5 text-left"
            >
              {/* Rank */}
              <span className="text-xs text-gray-600 w-4 text-center font-mono">{move.rank}</span>

              {/* SAN */}
              <span className={`font-mono font-semibold text-sm ${i === 0 ? 'text-white' : 'text-gray-300'}`}>
                {move.san || move.uci}
              </span>

              {/* UCI */}
              <span className="text-xs text-gray-600 font-mono">{move.uci}</span>

              {/* Eval */}
              <span className={`ml-auto font-mono text-sm font-bold ${evalColor}`}>
                {evalDisplay}
              </span>

              {/* Expand toggle */}
              {move.pv_san?.length > 1 && (
                <span className="text-gray-600 ml-1">
                  {isExpanded ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
                </span>
              )}
            </button>

            {/* PV expansion */}
            <AnimatePresence>
              {isExpanded && move.pv_san?.length > 1 && (
                <motion.div
                  initial={{ height: 0, opacity: 0 }}
                  animate={{ height: 'auto', opacity: 1 }}
                  exit={{ height: 0, opacity: 0 }}
                  transition={{ duration: 0.2 }}
                  className="overflow-hidden"
                >
                  <div className="px-3 pb-3 pt-0">
                    <div className="border-t border-gray-700/50 pt-2">
                      <p className="text-xs text-gray-500 mb-1.5">Continuation:</p>
                      <div className="flex flex-wrap gap-1.5">
                        {move.pv_san.slice(0, 8).map((san, j) => (
                          <span key={j} className="text-xs font-mono bg-gray-800 px-1.5 py-0.5 rounded text-gray-300">
                            {san}
                          </span>
                        ))}
                      </div>
                    </div>
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
          </div>
        )
      })}
    </div>
  )
}

// ── Threats Tab ────────────────────────────────────────────────────────────

const THREAT_COLORS: Record<string, string> = {
  hanging: 'bg-red-500/20 text-red-400 border-red-500/30',
  capture: 'bg-orange-500/20 text-orange-400 border-orange-500/30',
  fork: 'bg-yellow-500/20 text-yellow-400 border-yellow-500/30',
  pin: 'bg-purple-500/20 text-purple-400 border-purple-500/30',
  skewer: 'bg-blue-500/20 text-blue-400 border-blue-500/30',
}

function ThreatsTab({ threats }: { threats: Threat[] }) {
  if (!threats.length) {
    return <EmptyState message="No immediate threats detected." icon="✅" />
  }

  return (
    <div className="flex flex-col gap-2">
      {threats.map((t, i) => (
        <div key={i} className={`flex items-center gap-2 p-2.5 rounded-lg border text-xs ${
          THREAT_COLORS[t.threat_type] ?? 'bg-gray-800 text-gray-400 border-gray-700'
        }`}>
          <AlertTriangle size={12} className="flex-shrink-0" />
          <div className="flex-1 min-w-0">
            <span className="font-mono font-medium">{t.attacker_piece}</span>
            <span className="text-gray-500 mx-1">on</span>
            <span className="font-mono">{t.attacker_square}</span>
            <span className="text-gray-500 mx-1">→</span>
            <span className="font-mono font-medium">{t.target_piece}</span>
            <span className="text-gray-500 mx-1">on</span>
            <span className="font-mono">{t.target_square}</span>
          </div>
          <span className="capitalize text-xs opacity-70 flex-shrink-0">{t.threat_type}</span>
        </div>
      ))}
    </div>
  )
}

// ── Detections Tab ─────────────────────────────────────────────────────────

const PIECE_LABELS: Record<string, string> = {
  wK: '♔', wQ: '♕', wR: '♖', wB: '♗', wN: '♘', wP: '♙',
  bK: '♚', bQ: '♛', bR: '♜', bB: '♝', bN: '♞', bP: '♟',
}

function DetectionsTab({ detections }: { detections: PieceDetection[] }) {
  const pieces = detections.filter(d => d.piece_type !== 'empty' && !d.piece_type.includes('empty'))

  if (!pieces.length) {
    return <EmptyState message="No piece detection data." />
  }

  const sorted = [...pieces].sort((a, b) => {
    // Sort by file then rank
    if (a.square[0] !== b.square[0]) return a.square[0].localeCompare(b.square[0])
    return parseInt(a.square[1]) - parseInt(b.square[1])
  })

  const avgConf = pieces.reduce((sum, p) => sum + p.confidence, 0) / pieces.length

  return (
    <div className="flex flex-col gap-3">
      <div className="flex items-center justify-between text-xs text-gray-500">
        <span>{pieces.length} pieces detected</span>
        <span>Avg confidence: <span className={avgConf > 0.85 ? 'text-emerald-400' : 'text-yellow-400'}>
          {(avgConf * 100).toFixed(0)}%
        </span></span>
      </div>

      <div className="grid grid-cols-4 gap-1.5 max-h-64 overflow-y-auto pr-1">
        {sorted.map((d, i) => (
          <div
            key={i}
            className={`flex flex-col items-center gap-0.5 p-1.5 rounded-lg border text-center ${
              d.confidence > 0.85
                ? 'bg-gray-800/60 border-gray-700'
                : 'bg-yellow-500/5 border-yellow-500/20'
            }`}
          >
            <span className="text-lg leading-none">{PIECE_LABELS[d.piece_type] ?? '?'}</span>
            <span className="text-xs font-mono text-gray-400">{d.square}</span>
            <span className={`text-xs font-mono ${d.confidence > 0.85 ? 'text-gray-600' : 'text-yellow-500'}`}>
              {(d.confidence * 100).toFixed(0)}%
            </span>
          </div>
        ))}
      </div>
    </div>
  )
}

// ── Info Tab ───────────────────────────────────────────────────────────────

function InfoTab({ result }: { result: any }) {
  const rows = [
    { label: 'Status', value: result.status },
    { label: 'Board detected', value: result.board_detected ? 'Yes ✓' : 'No ✗' },
    { label: 'Orientation', value: result.orientation ?? '—' },
    { label: 'Turn', value: result.turn === 'w' ? 'White' : result.turn === 'b' ? 'Black' : '—' },
    { label: 'Castling', value: result.castling_rights || '—' },
    { label: 'Piece confidence', value: result.piece_confidence ? `${(result.piece_confidence * 100).toFixed(1)}%` : '—' },
    { label: 'Engine depth', value: result.depth_reached ?? '—' },
    { label: 'Processing time', value: result.processing_ms ? `${result.processing_ms}ms` : '—' },
    { label: 'Job ID', value: result.job_id?.slice(0, 8) + '…' },
  ]

  return (
    <div className="flex flex-col gap-0 divide-y divide-gray-800/60">
      {rows.map((row, i) => (
        <div key={i} className="flex items-center justify-between py-2 text-xs">
          <span className="text-gray-500">{row.label}</span>
          <span className="text-gray-300 font-mono">{String(row.value)}</span>
        </div>
      ))}
      {result.error_message && (
        <div className="pt-3">
          <p className="text-xs text-red-400 bg-red-400/10 border border-red-400/20 rounded-lg p-2">
            {result.error_message}
          </p>
        </div>
      )}
    </div>
  )
}

// ── Empty state ────────────────────────────────────────────────────────────

function EmptyState({ message, icon = '—' }: { message: string; icon?: string }) {
  return (
    <div className="flex flex-col items-center justify-center py-10 gap-2 text-gray-600">
      <span className="text-2xl">{icon}</span>
      <p className="text-sm">{message}</p>
    </div>
  )
}
