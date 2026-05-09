/**
 * Global Zustand store — manages the entire analysis lifecycle.
 * Handles upload, polling, and result state.
 */
import { create } from 'zustand'
import { devtools } from 'zustand/middleware'
import { analysisApi } from '@/lib/api'
import type { AnalysisResult, AnalysisState, JobStatus } from '@/types/api'

interface AnalysisStore extends AnalysisState {
  // Actions
  uploadImage: (file: File, options?: UploadOptions) => Promise<void>
  uploadUrl: (url: string, options?: UploadOptions) => Promise<void>
  pollJobStatus: (jobId: string) => Promise<void>
  reset: () => void
  setError: (error: string | null) => void
}

interface UploadOptions {
  platformHint?: string
  turn?: 'w' | 'b'
}

const INITIAL_STATE: AnalysisState = {
  jobId: null,
  uploadedImageUrl: null,
  result: null,
  isUploading: false,
  isPolling: false,
  error: null,
  progress: 0,
}

const POLL_INTERVAL_MS = 1500
const MAX_POLL_ATTEMPTS = 60  // 90 seconds max

export const useAnalysisStore = create<AnalysisStore>()(
  devtools(
    (set, get) => ({
      ...INITIAL_STATE,

      uploadImage: async (file, options = {}) => {
        set({ isUploading: true, error: null, result: null, progress: 5 })
        try {
          const response = await analysisApi.uploadImage(file, options)
          set({
            jobId: response.job_id,
            uploadedImageUrl: response.image_url,
            isUploading: false,
            progress: 20,
          })
          await get().pollJobStatus(response.job_id)
        } catch (err: any) {
          set({ isUploading: false, error: err.message || 'Upload failed', progress: 0 })
        }
      },

      uploadUrl: async (url, options = {}) => {
        set({ isUploading: true, error: null, result: null, progress: 5 })
        try {
          const response = await analysisApi.uploadUrl(url, options)
          set({
            jobId: response.job_id,
            uploadedImageUrl: response.image_url,
            isUploading: false,
            progress: 20,
          })
          await get().pollJobStatus(response.job_id)
        } catch (err: any) {
          set({ isUploading: false, error: err.message || 'URL fetch failed', progress: 0 })
        }
      },

      pollJobStatus: async (jobId) => {
        set({ isPolling: true })
        let attempts = 0

        const poll = async (): Promise<void> => {
          if (attempts >= MAX_POLL_ATTEMPTS) {
            set({ isPolling: false, error: 'Analysis timed out. Please try again.' })
            return
          }

          try {
            const status = await analysisApi.getJobStatus(jobId)
            const progressMap: Record<JobStatus, number> = {
              queued: 25,
              processing: 60,
              done: 100,
              failed: 0,
            }
            set({ progress: progressMap[status.status] || 30 })

            if (status.status === 'done') {
              const result = await analysisApi.getAnalysis(jobId)
              set({ result, isPolling: false, progress: 100 })
              return
            }

            if (status.status === 'failed') {
              set({
                isPolling: false,
                error: 'Analysis failed. Please try a clearer image.',
                progress: 0,
              })
              return
            }

            attempts++
            await delay(POLL_INTERVAL_MS)
            await poll()
          } catch (err: any) {
            if (err.response?.status === 202) {
              // Still processing — normal
              attempts++
              await delay(POLL_INTERVAL_MS)
              await poll()
            } else {
              set({ isPolling: false, error: err.message || 'Polling error' })
            }
          }
        }

        await poll()
      },

      setError: (error) => set({ error }),

      reset: () => set(INITIAL_STATE),
    }),
    { name: 'analysis-store' }
  )
)

const delay = (ms: number) => new Promise((r) => setTimeout(r, ms))
