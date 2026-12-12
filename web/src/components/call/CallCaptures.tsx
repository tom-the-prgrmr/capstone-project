import { useEffect, useRef, useState } from 'react'
import { config } from '../../config'
import { formatScore } from '../../lib/format'
import type { Capture } from '../../types/call'
import Button from '../ui/Button'
import GlassCard from '../ui/GlassCard'

/** Ảnh chụp lại các khung hình có khung đỏ, một hàng cuộn ngang, mới nhất ở đầu; bấm một ảnh để xem lớn. */
export default function CallCaptures({ captures }: { captures: Capture[] }) {
  const [openId, setOpenId] = useState<number | null>(null)
  const dialogRef = useRef<HTMLDialogElement>(null)
  // ảnh đang xem có thể vừa bị đẩy khỏi danh sách: khi đó hộp thoại tự đóng
  const open = captures.find((capture) => capture.id === openId) ?? null

  useEffect(() => {
    const dialog = dialogRef.current
    if (open && !dialog?.open) dialog?.showModal()
    if (!open && dialog?.open) dialog.close()
  }, [open])

  return (
    <GlassCard as="section" aria-labelledby="captures-title" className="min-w-0 px-4 py-4">
      <h2 id="captures-title" className="text-sm font-semibold">
        Ảnh có khuôn mặt bị nghi {captures.length > 0 && <span className="text-secondary">({captures.length})</span>}
      </h2>
      {captures.length === 0 ? (
        <p className="mt-2 text-sm text-secondary">Khi khung quanh mặt chuyển đỏ, khung hình đó được chụp lại ở đây. Ảnh chỉ nằm trong trình duyệt, không lưu lại.</p>
      ) : (
        <ul className="mt-3 flex snap-x gap-2 overflow-x-auto pb-2">
          {[...captures].reverse().map((capture) => (
            <li key={capture.id} className="w-40 shrink-0 snap-start">
              <button
                type="button"
                onClick={() => setOpenId(capture.id)}
                className="block w-full cursor-pointer overflow-hidden rounded-xl border border-line text-left hover:border-critical focus-visible:outline-2 focus-visible:outline-critical"
              >
                <img src={capture.url} alt={`Khung hình lúc ${capture.time}, điểm ${formatScore(capture.score)}`} className="aspect-video w-full bg-black object-contain" />
                <span className="flex justify-between px-2 py-1 text-xs tabular-nums">
                  <time>{capture.time}</time>
                  <span className="font-semibold text-critical">{formatScore(capture.score)}</span>
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}

      <dialog
        ref={dialogRef}
        onClose={() => setOpenId(null)}
        aria-label="Xem ảnh khuôn mặt bị nghi"
        className="m-auto w-[min(56rem,calc(100vw-2rem))] rounded-[1.25rem] bg-[var(--surface)] p-4 text-primary shadow-2xl backdrop:bg-black/70"
      >
        {open && (
          <>
            <img src={open.url} alt={`Khung hình lúc ${open.time}`} className="max-h-[70vh] w-full rounded-xl bg-black object-contain" />
            <p className="mt-3 text-sm">
              Lúc <time className="tabular-nums">{open.time}</time> · điểm <strong className="text-critical">{formatScore(open.score)}</strong> · ngưỡng {formatScore(open.threshold, 4)}
            </p>
            <p className="mt-1 text-sm text-secondary">Một khung đỏ chưa phải kết luận: cảnh báo chỉ bật khi ít nhất {config.alertFrames} trong {config.scoreWindow} khung hình gần nhất vượt ngưỡng.</p>
            <div className="mt-4 flex justify-end gap-2">
              <a href={open.url} download={`khung-nghi-${open.time.replaceAll(':', '')}.jpg`} className="btn">
                Tải ảnh
              </a>
              <Button variant="primary" onClick={() => setOpenId(null)}>
                Đóng
              </Button>
            </div>
          </>
        )}
      </dialog>
    </GlassCard>
  )
}
