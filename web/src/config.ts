/** Cấu hình của web. Giá trị VITE_* lấy từ file .env (xem .env.example). */
export const config = {
  apiBase: import.meta.env.VITE_API_BASE ?? '',
  /** Khoảng cách giữa hai khung hình gửi đi chấm điểm */
  frameIntervalMs: 333,
  /** Số khung hình gần nhất được xét (15 khung = 5 giây) */
  scoreWindow: 15,
  /** Cảnh báo khi ít nhất chừng này khung hình trong cửa sổ vượt ngưỡng */
  alertFrames: 4,
  /** Tiếng của cuộc gọi được cắt thành từng đoạn dài chừng này để kiểm tra lời nói */
  audioChunkMs: 5_000,
  /** Lời thoại theo thời gian thực: ngừng nói chừng này thì coi là hết câu và đưa câu đi kiểm tra */
  sentencePauseMs: 1200,
  /** Câu dài quá chừng này ký tự mà chưa có dấu câu thì cắt luôn, để không chờ quá lâu mới kiểm tra */
  maxSentenceChars: 300,
  /** Đoạn tiếng ngắn hơn mức này không gửi đi (hay bị chuyển thành văn bản bịa) */
  minAudioChunkMs: 2_000,
  /** Ảnh chụp khung đỏ cách nhau ít nhất chừng này, để không đầy ảnh gần giống nhau */
  captureGapMs: 1000,
  /** Chỉ giữ chừng này ảnh chụp khung đỏ gần nhất (trong trình duyệt, không lưu) */
  maxCaptures: 24,
  /** Chất lượng JPEG của khung hình gửi đi chấm: 0,9 làm số khung vượt ngưỡng của clip đổi mặt tụt từ 93 xuống 70/341 */
  frameJpegQuality: 0.95,
  /** Khung hình rộng hơn mức này được thu nhỏ trước khi gửi */
  maxFrameWidth: 1280,
  /** Trang Giám sát tự tải lại số liệu sau mỗi khoảng này */
  statsRefreshMs: 5000,
} as const
