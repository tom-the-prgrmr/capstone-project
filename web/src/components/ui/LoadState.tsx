interface LoadStateProps {
  loading: boolean
  error: string | null
  /** Tên thứ đang tải, ghép vào câu báo lỗi: "Không tải được <what>" */
  what: string
}

/** Dòng "đang tải" và báo lỗi dùng chung cho các trang đọc dữ liệu từ API. */
export default function LoadState({ loading, error, what }: LoadStateProps) {
  if (error)
    return (
      <p role="alert">
        Không tải được {what}: {error}
      </p>
    )
  if (loading) return <p>Đang tải…</p>
  return null
}
