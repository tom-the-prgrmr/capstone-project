import { config } from '../config'

export interface Face {
  /** x, y, rộng, cao trên khung hình đã gửi */
  box: [number, number, number, number]
  score: number
  /** Grad-CAM 7×7 (0..1), chỉ có khi mặt vượt ngưỡng; phủ lên hình vuông cạnh 2 × chiều cao khung, cùng tâm với khung */
  heatmap?: number[][]
}

export interface FrameResult {
  faces: Face[]
  max_score: number | null
  threshold: number
  latency_ms: number
}

export interface AudioResult {
  /** Lời nói của đoạn vừa gửi; chỉ để hiện cho người dùng, máy chủ không lưu */
  text: string
  scam: boolean
  money_request: boolean
  /** Có yêu cầu chuyển tiền: bắt buộc xác minh qua kênh thứ hai, bất kể điểm khuôn mặt */
  verify_required: boolean
  /** false khi LLM lỗi và kết quả chỉ dựa trên từ khóa */
  llm_ok: boolean
  latency_ms: number
}

export interface EpochMetrics {
  epoch: number
  loss: number
  auc: number
  tpr_at_fpr_1pct: number
}

export interface TrainingRun {
  name: string
  mode: string
  train_size: number
  epochs: number
  seed: number
  best: EpochMetrics
  train_seconds: number
  max_gpu_celsius?: number | null
}

export interface EvaluationRun {
  name: string
  split: string
  images: number
  auc: number
  tpr_at_fpr_1pct: number
  threshold?: number
  /** 'CẠNH,CHẤT_LƯỢNG' nếu ảnh bị thu nhỏ và nén JPEG trước khi chấm */
  degrade?: string | null
  /** ảnh được tìm mặt rồi cắt lại như khi chạy thật */
  recrop?: boolean
  /** báo nhầm và bắt ảnh giả tại ngưỡng cảnh báo (chọn trên validation bản gốc) */
  fpr_at_threshold?: number
  tpr_at_threshold?: number
}

export interface Results {
  training: TrainingRun[]
  evaluation: EvaluationRun[]
}

export interface Stats {
  requests: number
  no_face: number
  above_threshold: number
  threshold: number
  latency_ms: { p50: number; p95: number } | null
  /** Số khung hình theo 10 khoảng điểm 0,0–0,1 … 0,9–1,0 */
  histogram: number[]
  /** Số lần người dùng bấm "Cảnh báo sai" */
  false_alarm_reports: number
  last_time: string | null
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(config.apiBase + path, init)
  if (!response.ok) throw new Error(`máy chủ trả về ${response.status}`)
  return response.json() as Promise<T>
}

export function checkFrame(frame: Blob): Promise<FrameResult> {
  const body = new FormData()
  body.append('file', frame, 'frame.jpg')
  return request('/api/frame', { method: 'POST', body })
}

export function checkAudio(chunk: Blob): Promise<AudioResult> {
  const body = new FormData()
  body.append('file', chunk, 'chunk.webm')
  return request('/api/audio', { method: 'POST', body })
}

/** Kiểm tra một câu đã chuyển thành văn bản (từ OpenAI Realtime); trả về cùng dạng với checkAudio */
export function checkText(text: string): Promise<AudioResult> {
  return request('/api/text', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text }) })
}

/** Khóa tạm thời để trình duyệt mở phiên chuyển giọng nói với OpenAI Realtime */
export function getRealtimeToken(): Promise<{ value: string; expires_at: number }> {
  return request('/api/realtime-token', { method: 'POST' })
}

export function reportFalseAlarm(score: number | null): Promise<unknown> {
  return request('/api/feedback', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ score }) })
}

export const getResults = () => request<Results>('/api/results')
export const getStats = () => request<Stats>('/api/stats')
