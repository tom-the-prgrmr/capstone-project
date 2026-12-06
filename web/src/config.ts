/** Cấu hình của web. Giá trị VITE_* lấy từ file .env (xem .env.example). */
export const config = {
  apiBase: import.meta.env.VITE_API_BASE ?? '',
  /** Khoảng cách giữa hai khung hình gửi đi chấm điểm */
  frameIntervalMs: 1000,
  /** Số khung hình gần nhất được xét */
  scoreWindow: 5,
  /** Cảnh báo khi ít nhất chừng này khung hình trong cửa sổ vượt ngưỡng */
  alertFrames: 3,
  /** Tiếng của cuộc gọi được cắt thành từng đoạn dài chừng này để kiểm tra lời nói */
  audioChunkMs: 10_000,
  /** Ô lời thoại chỉ giữ chừng này đoạn gần nhất (chỉ nằm trong trình duyệt, không lưu) */
  transcriptLines: 30,
  /** Khung hình rộng hơn mức này được thu nhỏ trước khi gửi */
  maxFrameWidth: 1280,
  /** Trang Giám sát tự tải lại số liệu sau mỗi khoảng này */
  statsRefreshMs: 5000,
} as const
