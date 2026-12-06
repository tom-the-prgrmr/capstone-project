import { useEffect, useRef } from 'react'
import type { AudioResult } from '../../lib/api'
import Button from '../ui/Button'
import { WarningIcon } from '../ui/icons'

interface VerifyDialogProps {
  /** Đoạn lời nói có yêu cầu chuyển tiền; null thì hộp thoại đóng */
  request: AudioResult | null
  onClose: () => void
}

/** Hộp thoại bắt buộc xác minh qua kênh thứ hai. Hiện với mọi yêu cầu chuyển tiền, kể cả khi khuôn mặt không bị cảnh báo. */
export default function VerifyDialog({ request, onClose }: VerifyDialogProps) {
  const dialogRef = useRef<HTMLDialogElement>(null)

  useEffect(() => {
    const dialog = dialogRef.current
    if (request && !dialog?.open) dialog?.showModal()
    if (!request && dialog?.open) dialog.close()
  }, [request])

  return (
    <dialog
      ref={dialogRef}
      onClose={onClose}
      aria-labelledby="verify-title"
      className="m-auto w-[min(32rem,calc(100vw-2rem))] rounded-[1.25rem] bg-[var(--surface)] p-6 text-primary shadow-2xl backdrop:bg-black/60"
    >
      <h2 id="verify-title" className="flex items-center gap-2 text-lg font-semibold text-critical">
        <WarningIcon />
        Xác minh qua kênh khác trước khi chuyển tiền
      </h2>
      <p className="mt-3">
        Người gọi vừa yêu cầu chuyển tiền. Đừng chuyển cho tới khi bạn đã gọi lại người này bằng số điện thoại đã lưu sẵn, hoặc gặp trực tiếp.
      </p>
      {request?.scam && <p className="mt-2 font-semibold">Lời nói còn có dấu hiệu lừa đảo: ép làm ngay, đòi giữ kín hoặc bỏ qua quy trình.</p>}
      {request && (
        <blockquote className="mt-3 border-l-4 border-line pl-3 text-sm text-secondary">
          <span className="block font-medium">Lời vừa nghe được:</span>
          {request.text}
        </blockquote>
      )}
      <p className="mt-3 text-sm text-secondary">
        Quy tắc này áp dụng cho mọi yêu cầu chuyển tiền, kể cả khi khuôn mặt không bị cảnh báo. Cuộc gọi không bị ngắt.
      </p>
      <div className="mt-5 flex justify-end">
        <Button variant="primary" onClick={onClose}>
          Tôi sẽ xác minh trước khi chuyển
        </Button>
      </div>
    </dialog>
  )
}
