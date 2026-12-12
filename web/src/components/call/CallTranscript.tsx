import { useEffect, useRef } from 'react'
import type { TranscriptLine } from '../../types/call'
import Button from '../ui/Button'
import GlassCard from '../ui/GlassCard'

/** Tải cả cuộc trò chuyện thành file .txt, tạo ngay trong trình duyệt (không qua server). */
function downloadTranscript(lines: TranscriptLine[]) {
  const text = lines.map((line) => `${line.time}  ${line.flagged ? '[Yêu cầu chuyển tiền] ' : ''}${line.text}`).join('\n')
  const url = URL.createObjectURL(new Blob([text], { type: 'text/plain;charset=utf-8' }))
  const link = document.createElement('a')
  link.href = url
  // sv-SE cho dạng "2026-12-12 11:28" theo giờ máy, không phải UTC
  link.download = `loi-thoai-${new Date().toLocaleString('sv-SE').slice(0, 16).replace(/[-: ]/g, '')}.txt`
  link.click()
  URL.revokeObjectURL(url)
}

/** Ô lời thoại dưới video: mỗi câu một dòng, dòng mới nhất ở dưới cùng, câu đang nói dở hiện mờ; giữ cả cuộc trò chuyện để tải về. */
export default function CallTranscript({ lines, partial }: { lines: TranscriptLine[]; partial: string }) {
  const listRef = useRef<HTMLOListElement>(null)

  // có dòng mới thì cuộn xuống cuối
  useEffect(() => {
    listRef.current?.scrollTo({ top: listRef.current.scrollHeight })
  }, [lines, partial])

  return (
    <GlassCard as="section" aria-labelledby="transcript-title" className="px-4 py-4">
      <div className="flex items-center justify-between gap-2">
        <h2 id="transcript-title" className="text-sm font-semibold">
          Lời thoại {lines.length > 0 && <span className="text-secondary">({lines.length} đoạn)</span>}
        </h2>
        {lines.length > 0 && <Button onClick={() => downloadTranscript(lines)}>Tải lời thoại</Button>}
      </div>
      {lines.length === 0 && !partial ? (
        <p className="mt-2 text-sm text-secondary">Lời nói trong cuộc gọi sẽ hiện ở đây ngay sau mỗi câu. Không lưu lại.</p>
      ) : (
        <ol ref={listRef} role="log" aria-label="Lời thoại của cuộc gọi" tabIndex={0} className="mt-2 grid max-h-48 gap-2 overflow-y-auto text-sm">
          {lines.map((line) => (
            <li key={line.id} className="grid grid-cols-[4.5rem_1fr] gap-2">
              <time className="tabular-nums text-secondary">{line.time}</time>
              <span className={line.flagged ? 'font-semibold text-critical' : ''}>
                {/* thay cho hộp thoại xác minh: nhắc ngay trên dòng, không chặn màn hình */}
                {line.flagged && <span className="mr-1">[Yêu cầu chuyển tiền: hãy xác minh qua kênh khác trước khi chuyển]</span>}
                {line.text}
              </span>
            </li>
          ))}
          {partial && (
            <li className="grid grid-cols-[4.5rem_1fr] gap-2 text-secondary italic">
              <span>đang nói…</span>
              <span>{partial}</span>
            </li>
          )}
        </ol>
      )}
    </GlassCard>
  )
}
