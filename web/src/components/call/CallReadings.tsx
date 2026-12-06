import { config } from '../../config'
import { formatScore } from '../../lib/format'
import type { CallReading } from '../../types/call'
import GlassCard from '../ui/GlassCard'

interface CallReadingsProps {
  reading: CallReading | null
  audioNote: string
}

/** Số liệu của lần chấm gần nhất: điểm, ngưỡng, số khuôn mặt, độ trễ, tình trạng âm thanh. */
export default function CallReadings({ reading, audioNote }: CallReadingsProps) {
  const rows: [string, string][] = [
    ['Điểm khung hình gần nhất', reading?.score != null ? formatScore(reading.score, 4) : '–'],
    ['Ngưỡng cảnh báo', reading ? formatScore(reading.threshold, 4) : '–'],
    [`Khung hình vượt ngưỡng (cảnh báo từ ${config.alertFrames})`, reading ? `${reading.suspectFrames} / ${config.scoreWindow}` : '–'],
    ['Số khuôn mặt', reading ? String(reading.faces) : '–'],
    ['Độ trễ', reading ? `${reading.latencyMs} ms` : '–'],
    ['Âm thanh', audioNote],
  ]

  return (
    <GlassCard as="dl" className="grid gap-3 px-4 py-4 text-sm">
      {rows.map(([label, value]) => (
        <div key={label}>
          <dt className="text-secondary">{label}</dt>
          <dd className="font-medium tabular-nums">{value}</dd>
        </div>
      ))}
    </GlassCard>
  )
}
