/** Cấu hình của web. Giá trị VITE_* lấy từ file .env (xem .env.example). */
export const config = {
  apiBase: import.meta.env.VITE_API_BASE ?? '',
  /** Khoảng cách giữa hai khung hình gửi đi chấm điểm */
  frameIntervalMs: 1000,
  /** Số khung hình gần nhất dùng để tính điểm trung bình */
  scoreWindow: 5,
  /** Khung hình rộng hơn mức này được thu nhỏ trước khi gửi */
  maxFrameWidth: 1280,
  /** Trang Giám sát tự tải lại số liệu sau mỗi khoảng này */
  statsRefreshMs: 5000,
} as const
