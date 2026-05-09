// Shared TypeScript types mirroring the Pydantic schemas

export type JobStatus = 'queued' | 'processing' | 'done' | 'failed'

export interface BoundingBox {
  x: number
  y: number
  w: number
  h: number
}

export interface PieceDetection {
  square: string       // e.g. "e4"
  piece_type: string   // e.g. "wP"
  confidence: number
  bbox: BoundingBox
}

export interface BoardCorners {
  tl: [number, number]
  tr: [number, number]
  br: [number, number]
  bl: [number, number]
}

export interface CandidateMove {
  rank: number
  uci: string
  san: string
  evaluation_cp: number | null
  evaluation_mate: number | null
  pv: string[]
  pv_san: string[]
}

export interface Threat {
  attacker_square: string
  attacker_piece: string
  target_square: string
  target_piece: string
  threat_type: string
}

export interface AnalysisResult {
  job_id: string
  status: JobStatus
  created_at: string
  processing_ms: number | null

  // Board detection
  board_detected: boolean
  board_corners: BoardCorners | null
  perspective_corrected_url: string | null
  orientation: 'white' | 'black' | null

  // Position
  fen: string | null
  turn: 'w' | 'b' | null
  castling_rights: string | null
  piece_confidence: number | null
  detections: PieceDetection[]

  // Engine
  best_move_uci: string | null
  best_move_san: string | null
  evaluation_cp: number | null
  evaluation_mate: number | null
  depth_reached: number | null
  candidate_moves: CandidateMove[]
  threats: Threat[]

  error_message: string | null
}

export interface UploadResponse {
  job_id: string
  image_url: string
  status: string
  message: string
}

export interface JobStatusResponse {
  job_id: string
  status: JobStatus
  progress_pct: number | null
  message: string | null
}

// UI state types
export interface AnalysisState {
  jobId: string | null
  uploadedImageUrl: string | null
  result: AnalysisResult | null
  isUploading: boolean
  isPolling: boolean
  error: string | null
  progress: number
}
