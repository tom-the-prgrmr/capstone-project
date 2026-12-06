import PageHeader from '../components/layout/PageHeader'
import ScoreHistogram from '../components/monitoring/ScoreHistogram'
import GlassCard from '../components/ui/GlassCard'
import LoadState from '../components/ui/LoadState'
import StatTile from '../components/ui/StatTile'
import { config } from '../config'
import { useFetch } from '../hooks/useFetch'
import { getStats } from '../lib/api'
import { formatCount, formatPercent } from '../lib/format'

export default function MonitoringPage() {
  const { data, error, loading } = useFetch(getStats, config.statsRefreshMs)
  const withFace = data ? data.requests - data.no_face : 0

  return (
    <>
      <PageHeader
        title="Giám sát"
        description="Số liệu vận hành tính từ log của máy chủ (chỉ ghi điểm và độ trễ, không ghi hình). Tự cập nhật sau mỗi vài giây."
      />
      <LoadState loading={loading} error={error} what="số liệu" />
      {data && data.requests === 0 && <p>Chưa có khung hình nào được chấm. Mở trang Cuộc gọi và bắt đầu kiểm tra.</p>}
      {data && data.requests > 0 && (
        <>
          <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
            <StatTile label="Khung hình đã chấm" value={formatCount(data.requests)} />
            <StatTile
              label="Khung hình vượt ngưỡng"
              value={withFace ? formatPercent(data.above_threshold / withFace) : '–'}
              note={`${formatCount(data.above_threshold)} trên ${formatCount(withFace)} khung hình có mặt`}
            />
            <StatTile label="Không thấy khuôn mặt" value={formatPercent(data.no_face / data.requests)} note={`${formatCount(data.no_face)} khung hình`} />
            <StatTile
              label="Độ trễ trung vị"
              value={`${data.latency_ms?.p50 ?? '–'} ms`}
              note={`95% khung hình xong trong ${data.latency_ms?.p95 ?? '–'} ms`}
            />
          </div>

          <p className="mt-4 text-sm text-secondary">Người dùng đã báo "cảnh báo sai" {formatCount(data.false_alarm_reports)} lần.</p>

          <GlassCard as="section" className="mt-4 px-5 py-4">
            <h2 className="mb-1 text-base font-semibold">Phân bố điểm</h2>
            <p className="mb-3 max-w-3xl text-sm text-secondary">
              Cuộc gọi bình thường dồn về bên trái. Nếu phân bố dịch dần sang phải mà không có sự cố nào, đó là dấu hiệu mô hình không còn hợp với
              dữ liệu thực tế.
            </p>
            <ScoreHistogram counts={data.histogram} threshold={data.threshold} />
          </GlassCard>

          <p className="mt-5 text-xs text-secondary">Khung hình gần nhất: {data.last_time ? new Date(data.last_time).toLocaleString('vi-VN') : '–'}</p>
        </>
      )}
    </>
  )
}
