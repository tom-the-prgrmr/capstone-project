import { useState } from 'react'
import { formatCount, formatScore } from '../../lib/format'

interface ScoreHistogramProps {
  /** Số khung hình theo 10 khoảng điểm đều nhau từ 0 đến 1 */
  counts: number[]
  threshold: number
}

const WIDTH = 640
const HEIGHT = 252
const PLOT = { left: 44, right: 12, top: 28, bottom: 46 }
const GAP = 2
const RADIUS = 4

const rangeLabel = (index: number, bins: number) => `${formatScore(index / bins, 1)}–${formatScore((index + 1) / bins, 1)}`

/** Cột bo góc ở đầu trên, chân cột vuông và bám vào trục. */
function barPath(x: number, y: number, width: number, height: number) {
  const r = Math.min(RADIUS, height, width / 2)
  return `M${x},${y + height}V${y + r}Q${x},${y} ${x + r},${y}H${x + width - r}Q${x + width},${y} ${x + width},${y + r}V${y + height}Z`
}

export default function ScoreHistogram({ counts, threshold }: ScoreHistogramProps) {
  const [active, setActive] = useState<number | null>(null)
  const bins = counts.length
  const max = Math.max(1, ...counts)
  const plotWidth = WIDTH - PLOT.left - PLOT.right
  const plotHeight = HEIGHT - PLOT.top - PLOT.bottom
  const slot = plotWidth / bins
  const baseline = PLOT.top + plotHeight
  const thresholdX = PLOT.left + threshold * plotWidth

  return (
    <figure>
      <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} role="group" aria-label="Phân bố điểm của các khung hình" className="w-full max-w-2xl">
        {[0, max].map((tick) => {
          const y = baseline - (tick / max) * plotHeight
          return (
            <g key={tick}>
              <line x1={PLOT.left} x2={WIDTH - PLOT.right} y1={y} y2={y} stroke="var(--border)" strokeWidth="1" />
              <text x={PLOT.left - 8} y={y + 4} textAnchor="end" fontSize="12" fill="var(--text-secondary)">
                {formatCount(tick)}
              </text>
            </g>
          )
        })}

        {counts.map((count, index) => {
          const height = (count / max) * plotHeight
          const x = PLOT.left + index * slot + GAP / 2
          return (
            <g
              key={index}
              tabIndex={0}
              role="img"
              aria-label={`Điểm ${rangeLabel(index, bins)}: ${formatCount(count)} khung hình`}
              onMouseEnter={() => setActive(index)}
              onMouseLeave={() => setActive(null)}
              onFocus={() => setActive(index)}
              onBlur={() => setActive(null)}
              className="outline-none"
            >
              {/* vùng bắt chuột cao hết biểu đồ, để cột thấp vẫn rê vào được */}
              <rect x={PLOT.left + index * slot} y={PLOT.top} width={slot} height={plotHeight} fill="transparent" />
              {count > 0 && (
                <path d={barPath(x, baseline - height, slot - GAP, height)} fill="var(--series)" opacity={active === null || active === index ? 1 : 0.55} />
              )}
            </g>
          )
        })}

        <line x1={thresholdX} x2={thresholdX} y1={PLOT.top - 6} y2={baseline} stroke="var(--text-secondary)" strokeWidth="1.5" strokeDasharray="4 3" />
        <text x={thresholdX - 6} y={PLOT.top - 10} textAnchor="end" fontSize="12" fill="var(--text-secondary)">
          ngưỡng cảnh báo {formatScore(threshold, 2)}
        </text>

        {[0, 0.2, 0.4, 0.6, 0.8, 1].map((tick) => (
          <text key={tick} x={PLOT.left + tick * plotWidth} y={baseline + 18} textAnchor="middle" fontSize="12" fill="var(--text-secondary)">
            {formatScore(tick, 1)}
          </text>
        ))}
        <text x={PLOT.left + plotWidth / 2} y={HEIGHT - 6} textAnchor="middle" fontSize="12" fill="var(--text-secondary)">
          Điểm giả cao nhất trong khung hình
        </text>

        {active !== null && (
          <text
            x={Math.min(Math.max(PLOT.left + (active + 0.5) * slot, PLOT.left + 70), WIDTH - PLOT.right - 70)}
            y={Math.max(PLOT.top + 12, baseline - (counts[active] / max) * plotHeight - 8)}
            textAnchor="middle"
            fontSize="13"
            fontWeight="600"
            fill="var(--text-primary)"
            stroke="var(--surface)"
            strokeWidth="4"
            paintOrder="stroke"
            pointerEvents="none"
          >
            {rangeLabel(active, bins)}: {formatCount(counts[active])} khung hình
          </text>
        )}
      </svg>

      <details className="mt-2 text-sm">
        <summary className="cursor-pointer text-secondary">Xem dạng bảng</summary>
        <table className="mt-2 border-collapse tabular-nums">
          <thead>
            <tr className="border-b border-line text-left text-secondary">
              <th scope="col" className="py-1 pr-8 font-medium">Khoảng điểm</th>
              <th scope="col" className="py-1 font-medium">Số khung hình</th>
            </tr>
          </thead>
          <tbody>
            {counts.map((count, index) => (
              <tr key={index} className="border-b border-line">
                <td className="py-1 pr-8">{rangeLabel(index, bins)}</td>
                <td className="py-1">{formatCount(count)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </figure>
  )
}
