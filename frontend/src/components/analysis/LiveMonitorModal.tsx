'use client'

import { useEffect, useRef, useState, useCallback } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { X, Radio, WifiOff, Wifi } from 'lucide-react'
import { LiveMonitorClient } from '@/lib/api'

interface LiveMonitorModalProps {
  onClose: () => void
}

interface LiveResult {
  fen: string | null
  best_move_uci: string | null
  best_move_san: string | null
  evaluation_cp: number | null
  candidate_moves: any[]
  timestamp: number
}

export function LiveMonitorModal({ onClose }: LiveMonitorModalProps) {
  const [connected, setConnected] = useState(false)
  const [active, setActive] = useState(false)
  const [result, setResult] = useState<LiveResult | null>(null)
  const [frameCount, setFrameCount] = useState(0)
  const [turn, setTurn] = useState<'w' | 'b'>('w')
  const [error, setError] = useState<string | null>(null)

  const clientRef = useRef<LiveMonitorClient | null>(null)
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null)
  const videoRef = useRef<HTMLVideoElement | null>(null)
  const canvasRef = useRef<HTMLCanvasElement | null>(null)

  useEffect(() => {
    const client = new LiveMonitorClient({
      onMessage: (data) => {
        if (data.type === 'position') {
          setResult({
            fen: data.fen,
            best_move_uci: data.best_move_uci,
            best_move_san: data.best_move_san,
            evaluation_cp: data.evaluation_cp,
            candidate_moves: data.candidate_moves ?? [],
            timestamp: Date.now(),
          })
          setFrameCount((n) => n + 1)
        } else if (data.type === 'error') {
          setError(data.message)
        }
      },
      onError: () => {
        setConnected(false)
        setError('WebSocket connection lost. Reconnecting…')
      },
    })
    client.connect()
    clientRef.current = client
    setConnected(true)

    return () => {
      client.disconnect()
      stopCapture()
    }
  }, [])

  const startCapture = useCallback(async () => {
    try {
      // Request screen capture
      const stream = await (navigator.mediaDevices as any).getDisplayMedia({
        video: { frameRate: 2, width: 1280, height: 720 },
      })

      if (videoRef.current) {
        videoRef.current.srcObject = stream
        await videoRef.current.play()
      }

      // Send frames every 800ms
      intervalRef.current = setInterval(() => {
        captureAndSend()
      }, 800)

      setActive(true)
      setError(null)
    } catch (err: any) {
      setError('Screen capture permission denied or unavailable.')
    }
  }, [turn])

  const stopCapture = useCallback(() => {
    if (intervalRef.current) {
      clearInterval(intervalRef.current)
      intervalRef.current = null
    }
    if (videoRef.current?.srcObject) {
      const tracks = (videoRef.current.srcObject as MediaStream).getTracks()
      tracks.forEach((t) => t.stop())
      videoRef.current.srcObject = null
    }
    setActive(false)
  }, [])

  const captureAndSend = useCallback(() => {
    const video = videoRef.current
    const canvas = canvasRef.current
    const client = clientRef.current
    if (!video || !canvas || !client) return

    const ctx = canvas.getContext('2d')
    if (!ctx) return

    canvas.width = video.videoWidth
    canvas.height = video.videoHeight
    ctx.drawImage(video, 0, 0)

    canvas.toBlob(
      (blob) => {
        if (!blob) return
        const reader = new FileReader()
        reader.onloadend = () => {
          const base64 = (reader.result as string).split(',')[1]
          client.sendFrame(base64, turn)
        }
        reader.readAsDataURL(blob)
      },
      'image/jpeg',
      0.7
    )
  }, [turn])

  const evalDisplay = result?.evaluation_cp !== null && result?.evaluation_cp !== undefined
    ? `${result.evaluation_cp > 0 ? '+' : ''}${(result.evaluation_cp / 100).toFixed(2)}`
    : null

  return (
    <AnimatePresence>
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        exit={{ opacity: 0 }}
        className="fixed inset-0 bg-gray-950/80 backdrop-blur-sm z-50 flex items-center justify-center p-4"
        onClick={(e) => { if (e.target === e.currentTarget) onClose() }}
      >
        <motion.div
          initial={{ scale: 0.95, opacity: 0 }}
          animate={{ scale: 1, opacity: 1 }}
          exit={{ scale: 0.95, opacity: 0 }}
          className="bg-gray-900 rounded-2xl border border-gray-700 w-full max-w-lg shadow-2xl overflow-hidden"
        >
          {/* Header */}
          <div className="flex items-center justify-between px-5 py-4 border-b border-gray-800">
            <div className="flex items-center gap-2.5">
              <div className={`w-2 h-2 rounded-full ${connected ? 'bg-emerald-400 animate-pulse' : 'bg-red-400'}`} />
              <span className="font-semibold text-white">Live Board Monitor</span>
            </div>
            <button onClick={onClose} className="text-gray-500 hover:text-gray-300 transition-colors">
              <X size={18} />
            </button>
          </div>

          {/* Body */}
          <div className="p-5 flex flex-col gap-5">
            {/* Status & controls */}
            <div className="flex items-center gap-3">
              <div className="flex items-center gap-2 text-sm">
                {connected ? (
                  <><Wifi size={14} className="text-emerald-400" /><span className="text-emerald-400">Connected</span></>
                ) : (
                  <><WifiOff size={14} className="text-red-400" /><span className="text-red-400">Disconnected</span></>
                )}
              </div>

              {active && (
                <span className="ml-auto text-xs text-gray-500 flex items-center gap-1">
                  <Radio size={10} className="text-emerald-400 animate-pulse" />
                  {frameCount} frames analyzed
                </span>
              )}
            </div>

            {/* Turn selector */}
            <div className="flex items-center gap-3">
              <span className="text-xs text-gray-500">Side to move:</span>
              <div className="flex rounded-md overflow-hidden border border-gray-700">
                {(['w', 'b'] as const).map((t) => (
                  <button
                    key={t}
                    onClick={() => setTurn(t)}
                    className={`px-3 py-1.5 text-xs font-medium transition-colors ${
                      turn === t ? 'bg-emerald-600 text-white' : 'bg-gray-800 text-gray-400 hover:text-gray-200'
                    }`}
                  >
                    {t === 'w' ? '⬜ White' : '⬛ Black'}
                  </button>
                ))}
              </div>
            </div>

            {/* Start/stop button */}
            <button
              onClick={active ? stopCapture : startCapture}
              disabled={!connected}
              className={`w-full py-3 rounded-xl font-medium text-sm transition-all ${
                active
                  ? 'bg-red-500/20 border border-red-500/40 text-red-400 hover:bg-red-500/30'
                  : 'bg-emerald-600 hover:bg-emerald-500 text-white disabled:opacity-50'
              }`}
            >
              {active ? '⏹ Stop Monitoring' : '▶ Start Screen Capture'}
            </button>

            {/* Instructions */}
            {!active && (
              <p className="text-xs text-gray-600 text-center">
                Share your screen, then switch to chess.com, lichess, or your board camera. Analysis runs automatically at ~1fps.
              </p>
            )}

            {/* Error */}
            {error && (
              <p className="text-xs text-red-400 bg-red-400/10 rounded-lg p-2.5 border border-red-400/20">
                {error}
              </p>
            )}

            {/* Live result */}
            <AnimatePresence>
              {result && (
                <motion.div
                  initial={{ opacity: 0, height: 0 }}
                  animate={{ opacity: 1, height: 'auto' }}
                  className="bg-gray-800/60 rounded-xl border border-gray-700 overflow-hidden"
                >
                  <div className="p-4 flex flex-col gap-3">
                    <div className="flex items-center justify-between">
                      <span className="text-xs text-gray-500 uppercase tracking-wide">Live analysis</span>
                      <span className="text-xs text-gray-600">
                        {new Date(result.timestamp).toLocaleTimeString()}
                      </span>
                    </div>

                    {result.best_move_san && (
                      <div className="flex items-center gap-3">
                        <span className="text-xs text-gray-500">Best move:</span>
                        <span className="text-white font-bold font-mono text-lg">{result.best_move_san}</span>
                        {evalDisplay && (
                          <span className="ml-auto text-sm font-mono text-emerald-400">{evalDisplay}</span>
                        )}
                      </div>
                    )}

                    {result.fen && (
                      <p className="text-xs font-mono text-gray-600 break-all">{result.fen}</p>
                    )}

                    {/* Mini candidates */}
                    {result.candidate_moves?.slice(0, 3).map((m: any, i: number) => (
                      <div key={i} className="flex items-center gap-2 text-xs">
                        <span className="text-gray-600 w-4 text-center">{i + 1}</span>
                        <span className="font-mono text-gray-300">{m.san || m.uci}</span>
                        <span className="ml-auto font-mono text-gray-500">
                          {m.evaluation_cp !== null ? `${m.evaluation_cp > 0 ? '+' : ''}${(m.evaluation_cp / 100).toFixed(2)}` : '—'}
                        </span>
                      </div>
                    ))}
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
          </div>

          {/* Hidden video + canvas for screen capture */}
          <video ref={videoRef} className="hidden" muted playsInline />
          <canvas ref={canvasRef} className="hidden" />
        </motion.div>
      </motion.div>
    </AnimatePresence>
  )
}
