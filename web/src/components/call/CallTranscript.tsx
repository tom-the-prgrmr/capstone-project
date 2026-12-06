import { useEffect, useRef } from 'react'
import type { TranscriptLine } from '../../types/call'
import GlassCard from '../ui/GlassCard'

/** Ô lời thoại dưới video: mỗi đoạn tiếng 10 giây một dòng, dòng mới nhất ở dưới cùng. */
export default function CallTranscript({ lines }: { lines: TranscriptLine[] }) {
  const listRef = useRef<HTMLOListElement>(null)

  // có dòng mới thì cuộn xuống cuối
  useEffect(() => {
    listRef.current?.scrollTo({ top: listRef.current.scrollHeight })
  }, [lines])

  return (
    <GlassCard as="section" aria-labelledby="transcript-title" className="px-4 py-4">
      <h2 id="transcript-title" className="text-sm font-semibold">
        Lời thoại
      </h2>
      {lines.length === 0 ? (
        <p className="mt-2 text-sm text-secondary">Lời nói trong cuộc gọi sẽ hiện ở đây, chậm khoảng 12 giây. Không lưu lại.</p>
      ) : (
        <ol ref={listRef} role="log" aria-label="Lời thoại của cuộc gọi" tabIndex={0} className="mt-2 grid max-h-48 gap-2 overflow-y-auto text-sm">
          {lines.map((line) => (
            <li key={line.time} className="grid grid-cols-[4.5rem_1fr] gap-2">
              <time className="tabular-nums text-secondary">{line.time}</time>
              <span className={line.flagged ? 'font-semibold text-critical' : ''}>
                {line.flagged && <span className="mr-1">[Yêu cầu chuyển tiền]</span>}
                {line.text}
              </span>
            </li>
          ))}
        </ol>
      )}
    </GlassCard>
  )
}
