/**
 * Typed API client for the Chess Vision backend.
 * All endpoints with full error handling.
 */
import axios, { AxiosError, AxiosInstance } from 'axios'
import type {
  AnalysisResult,
  JobStatusResponse,
  UploadResponse,
} from '@/types/api'

const BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1'
const WS_URL = process.env.NEXT_PUBLIC_WS_URL || 'ws://localhost:8000/api/v1/ws'

// ── Axios instance ─────────────────────────────────────────────────────────

function createClient(): AxiosInstance {
  const client = axios.create({
    baseURL: BASE_URL,
    timeout: 30_000,
  })

  // Response interceptor — normalise error messages
  client.interceptors.response.use(
    (r) => r,
    (error: AxiosError<{ detail: string }>) => {
      const detail = error.response?.data?.detail
      const msg = typeof detail === 'string'
        ? detail
        : error.message || 'An unexpected error occurred.'
      return Promise.reject(new Error(msg))
    }
  )

  return client
}

const client = createClient()

// ── API methods ────────────────────────────────────────────────────────────

export const analysisApi = {
  async uploadImage(
    file: File,
    options: { platformHint?: string; turn?: string } = {}
  ): Promise<UploadResponse> {
    const form = new FormData()
    form.append('file', file)
    if (options.platformHint) form.append('platform_hint', options.platformHint)
    if (options.turn) form.append('turn', options.turn)

    const { data } = await client.post<UploadResponse>('/upload/image', form, {
      headers: { 'Content-Type': 'multipart/form-data' },
      onUploadProgress: (e) => {
        // Progress is tracked in store via polling; raw upload progress isn't surfaced here
      },
    })
    return data
  },

  async uploadUrl(
    url: string,
    options: { platformHint?: string; turn?: string } = {}
  ): Promise<UploadResponse> {
    const { data } = await client.post<UploadResponse>('/upload/url', {
      url,
      platform_hint: options.platformHint,
      turn: options.turn,
    })
    return data
  },

  async getJobStatus(jobId: string): Promise<JobStatusResponse> {
    const { data } = await client.get<JobStatusResponse>(`/analysis/${jobId}/status`)
    return data
  },

  async getAnalysis(jobId: string): Promise<AnalysisResult> {
    const { data } = await client.get<AnalysisResult>(`/analysis/${jobId}`)
    return data
  },
}

// ── WebSocket client for live monitoring ──────────────────────────────────

export class LiveMonitorClient {
  private ws: WebSocket | null = null
  private onMessage: (data: any) => void
  private onError: (err: Event) => void

  constructor(callbacks: { onMessage: (d: any) => void; onError: (e: Event) => void }) {
    this.onMessage = callbacks.onMessage
    this.onError = callbacks.onError
  }

  connect() {
    this.ws = new WebSocket(`${WS_URL}/monitor`)
    this.ws.onmessage = (e) => {
      try {
        this.onMessage(JSON.parse(e.data))
      } catch {}
    }
    this.ws.onerror = this.onError
    this.ws.onclose = () => {
      // Auto-reconnect after 2s
      setTimeout(() => this.connect(), 2000)
    }
  }

  sendFrame(base64: string, turn: 'w' | 'b' = 'w') {
    if (this.ws?.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify({ action: 'frame', data: base64, turn }))
    }
  }

  ping() {
    if (this.ws?.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify({ action: 'ping' }))
    }
  }

  disconnect() {
    this.ws?.close()
    this.ws = null
  }
}
