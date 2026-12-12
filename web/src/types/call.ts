export type StatusKind = 'idle' | 'checking' | 'ok' | 'alert' | 'problem'

export interface CallStatus {
  kind: StatusKind
  text: string
}

/** Một đoạn lời nói đã chuyển thành văn bản, hiện ở ô lời thoại dưới video */
export interface TranscriptLine {
  id: number
  /** Giờ nhận được đoạn này, dạng HH:MM:SS */
  time: string
  text: string
  /** Đoạn này có yêu cầu chuyển tiền */
  flagged: boolean
}

/** Ảnh chụp lại một khung hình có khuôn mặt vượt ngưỡng (khung đỏ); chỉ nằm trong trình duyệt */
export interface Capture {
  id: number
  /** Giờ chụp, dạng HH:MM:SS */
  time: string
  /** Điểm cao nhất trong khung hình */
  score: number
  threshold: number
  /** Object URL của ảnh JPEG (khung hình kèm khung mặt và điểm) */
  url: string
}

/** Số liệu của lần chấm gần nhất, hiện ở bảng bên cạnh video */
export interface CallReading {
  /** Điểm của khung hình gần nhất; null khi chưa thấy khuôn mặt */
  score: number | null
  /** Số khung hình vượt ngưỡng trong cửa sổ gần nhất */
  suspectFrames: number
  threshold: number
  faces: number
  latencyMs: number
}
