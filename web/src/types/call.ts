export type StatusKind = 'idle' | 'checking' | 'ok' | 'alert' | 'problem'

export interface CallStatus {
  kind: StatusKind
  text: string
}

/** Số liệu của lần chấm gần nhất, hiện ở bảng bên cạnh video */
export interface CallReading {
  /** Điểm trung bình của các khung hình gần nhất; null khi chưa thấy khuôn mặt */
  mean: number | null
  threshold: number
  faces: number
  latencyMs: number
}
