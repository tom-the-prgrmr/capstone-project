import { useRef } from 'react'
import type { ChangeEvent } from 'react'
import Button from '../ui/Button'

interface CallControlsProps {
  running: boolean
  /** Máy tính: chia sẻ được tab/màn hình. Điện thoại: không, nên chọn video đã quay là cách chính */
  canShareScreen: boolean
  onShare: () => void
  onWebcam: () => void
  onClip: (file: File) => void
  onStop: () => void
}

/** Hàng nút chọn nguồn hình: chia sẻ cuộc gọi, webcam, phát clip, và nút dừng. */
export default function CallControls({ running, canShareScreen, onShare, onWebcam, onClip, onStop }: CallControlsProps) {
  const fileRef = useRef<HTMLInputElement>(null)

  function pickClip(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    event.target.value = '' // để chọn lại đúng file đó lần nữa vẫn chạy
    if (file) onClip(file)
  }

  return (
    <div className="flex flex-wrap gap-2">
      {canShareScreen && (
        <Button variant="primary" onClick={onShare}>
          Chia sẻ cuộc gọi
        </Button>
      )}
      {!canShareScreen && (
        <Button variant="primary" onClick={() => fileRef.current?.click()}>
          Chọn video cuộc gọi đã quay
        </Button>
      )}
      <Button onClick={onWebcam}>Dùng webcam</Button>
      {canShareScreen && <Button onClick={() => fileRef.current?.click()}>Phát một clip</Button>}
      <input ref={fileRef} type="file" accept="video/*" hidden onChange={pickClip} />
      <Button onClick={onStop} disabled={!running}>
        Dừng kiểm tra
      </Button>
    </div>
  )
}
