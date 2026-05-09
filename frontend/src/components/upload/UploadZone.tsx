'use client'

import { useCallback, useState } from 'react'
import { useDropzone } from 'react-dropzone'
import { motion, AnimatePresence } from 'framer-motion'
import { Upload, Link, X, Image as ImageIcon } from 'lucide-react'
import { useAnalysisStore } from '@/store/analysisStore'
import toast from 'react-hot-toast'

const MAX_SIZE_MB = 20
const ACCEPTED_TYPES = { 'image/jpeg': [], 'image/png': [], 'image/webp': [] }

type Mode = 'drop' | 'url'
type PlatformHint = 'chesscom' | 'lichess' | 'otb' | ''

export function UploadZone() {
  const { uploadImage, uploadUrl, isUploading } = useAnalysisStore()
  const [mode, setMode] = useState<Mode>('drop')
  const [urlInput, setUrlInput] = useState('')
  const [platform, setPlatform] = useState<PlatformHint>('')
  const [turn, setTurn] = useState<'w' | 'b'>('w')

  const onDrop = useCallback(async (accepted: File[], rejected: any[]) => {
    if (rejected.length > 0) {
      const err = rejected[0].errors[0]
      toast.error(err.code === 'file-too-large'
        ? `File too large (max ${MAX_SIZE_MB}MB)`
        : 'Unsupported file type. Use JPEG, PNG or WebP.')
      return
    }
    if (!accepted[0]) return
    await uploadImage(accepted[0], { platformHint: platform || undefined, turn })
  }, [uploadImage, platform, turn])

  const { getRootProps, getInputProps, isDragActive, isDragReject } = useDropzone({
    onDrop,
    accept: ACCEPTED_TYPES,
    maxSize: MAX_SIZE_MB * 1024 * 1024,
    maxFiles: 1,
    disabled: isUploading,
  })

  const handleUrlSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!urlInput.trim()) return
    try {
      new URL(urlInput)
    } catch {
      toast.error('Enter a valid URL.')
      return
    }
    await uploadUrl(urlInput.trim(), { platformHint: platform || undefined, turn })
  }

  return (
    <div className="w-full max-w-2xl flex flex-col gap-4">
      {/* Mode toggle */}
      <div className="flex rounded-lg bg-gray-900 p-1 gap-1 w-fit mx-auto border border-gray-800">
        {(['drop', 'url'] as Mode[]).map((m) => (
          <button
            key={m}
            onClick={() => setMode(m)}
            className={`px-4 py-1.5 rounded-md text-sm font-medium transition-all ${
              mode === m
                ? 'bg-gray-700 text-white shadow'
                : 'text-gray-400 hover:text-gray-200'
            }`}
          >
            {m === 'drop' ? 'Upload File' : 'From URL'}
          </button>
        ))}
      </div>

      {/* Options row */}
      <div className="flex gap-3 items-center justify-center flex-wrap">
        <div className="flex items-center gap-2">
          <span className="text-xs text-gray-500">Platform:</span>
          <select
            value={platform}
            onChange={(e) => setPlatform(e.target.value as PlatformHint)}
            className="bg-gray-900 border border-gray-700 text-gray-300 text-xs rounded-md px-2 py-1.5 focus:outline-none focus:ring-1 focus:ring-emerald-500"
          >
            <option value="">Auto-detect</option>
            <option value="chesscom">chess.com</option>
            <option value="lichess">lichess</option>
            <option value="otb">Real board (OTB)</option>
          </select>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-xs text-gray-500">Side to move:</span>
          <div className="flex rounded-md overflow-hidden border border-gray-700">
            {(['w', 'b'] as const).map((t) => (
              <button
                key={t}
                onClick={() => setTurn(t)}
                className={`px-3 py-1 text-xs font-medium transition-colors ${
                  turn === t ? 'bg-emerald-600 text-white' : 'bg-gray-900 text-gray-400 hover:text-gray-200'
                }`}
              >
                {t === 'w' ? '⬜ White' : '⬛ Black'}
              </button>
            ))}
          </div>
        </div>
      </div>

      <AnimatePresence mode="wait">
        {mode === 'drop' ? (
          <motion.div
            key="drop"
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -8 }}
          >
            <div
              {...getRootProps()}
              className={`
                relative flex flex-col items-center justify-center gap-5
                rounded-2xl border-2 border-dashed p-12 cursor-pointer
                transition-all duration-200 group
                ${isDragActive && !isDragReject ? 'border-emerald-400 bg-emerald-400/5' : ''}
                ${isDragReject ? 'border-red-500 bg-red-500/5' : ''}
                ${!isDragActive ? 'border-gray-700 hover:border-gray-500 bg-gray-900/50 hover:bg-gray-900' : ''}
              `}
            >
              <input {...getInputProps()} />

              <motion.div
                animate={isDragActive ? { scale: 1.1 } : { scale: 1 }}
                className={`w-16 h-16 rounded-2xl flex items-center justify-center transition-colors ${
                  isDragActive ? 'bg-emerald-400/20 text-emerald-400' : 'bg-gray-800 text-gray-500 group-hover:text-gray-300'
                }`}
              >
                {isDragActive ? (
                  <ImageIcon size={32} />
                ) : (
                  <Upload size={32} />
                )}
              </motion.div>

              <div className="text-center">
                <p className="text-gray-200 font-medium mb-1">
                  {isDragActive ? 'Drop it!' : 'Drop a board image here'}
                </p>
                <p className="text-gray-500 text-sm">
                  or <span className="text-emerald-400 underline">browse</span> · JPEG, PNG, WebP · max {MAX_SIZE_MB}MB
                </p>
              </div>

              <div className="flex gap-2 flex-wrap justify-center">
                {['chess.com screenshot', 'lichess screenshot', 'Real board photo', 'Printed diagram'].map((hint) => (
                  <span key={hint} className="text-xs px-2 py-1 bg-gray-800 text-gray-400 rounded-md">
                    {hint}
                  </span>
                ))}
              </div>
            </div>
          </motion.div>
        ) : (
          <motion.div
            key="url"
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -8 }}
          >
            <form
              onSubmit={handleUrlSubmit}
              className="flex flex-col gap-3 p-8 rounded-2xl bg-gray-900/50 border border-gray-700"
            >
              <label className="text-sm text-gray-400 font-medium">Image URL</label>
              <div className="flex gap-2">
                <div className="flex-1 relative">
                  <Link size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-500" />
                  <input
                    type="url"
                    value={urlInput}
                    onChange={(e) => setUrlInput(e.target.value)}
                    placeholder="https://example.com/board.png"
                    className="w-full bg-gray-800 border border-gray-700 rounded-lg pl-9 pr-4 py-2.5 text-sm text-gray-200 placeholder-gray-600 focus:outline-none focus:ring-2 focus:ring-emerald-500 focus:border-transparent"
                  />
                  {urlInput && (
                    <button type="button" onClick={() => setUrlInput('')} className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-500 hover:text-gray-300">
                      <X size={14} />
                    </button>
                  )}
                </div>
                <button
                  type="submit"
                  disabled={!urlInput || isUploading}
                  className="px-5 py-2.5 bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 disabled:cursor-not-allowed text-white text-sm font-medium rounded-lg transition-colors"
                >
                  Analyze
                </button>
              </div>
              <p className="text-xs text-gray-600">
                Direct links to board screenshots on chess.com, lichess, or any image URL.
              </p>
            </form>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}
