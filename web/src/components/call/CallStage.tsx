import type { RefObject } from 'react'
import GlassCard from '../ui/GlassCard'

interface CallStageProps {
  videoRef: RefObject<HTMLVideoElement | null>
  overlayRef: RefObject<HTMLCanvasElement | null>
  running: boolean
}

/** Khung hiện hình của cuộc gọi, có lớp canvas phủ lên để vẽ khung từng khuôn mặt. */
export default function CallStage({ videoRef, overlayRef, running }: CallStageProps) {
  return (
    <GlassCard tone="thin" className="p-2">
      <div className="grid min-h-64 place-items-center overflow-hidden rounded-[0.85rem] bg-black">
        {/* canvas phải trùng khít với video (không phải với khung đen) thì khung mặt mới vẽ đúng chỗ */}
        <div className={`relative w-full ${running ? '' : 'hidden'}`}>
          <video ref={videoRef} autoPlay muted playsInline className="block w-full" />
          <canvas ref={overlayRef} aria-hidden="true" className="absolute inset-0 h-full w-full" />
        </div>
        {!running && <p className="px-6 text-center text-sm text-white/70">Hình của cuộc gọi sẽ hiện ở đây</p>}
      </div>
    </GlassCard>
  )
}
