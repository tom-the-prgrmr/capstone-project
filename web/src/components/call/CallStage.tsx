import { useEffect, useState } from 'react'
import type { RefObject } from 'react'
import GlassCard from '../ui/GlassCard'
import { PauseIcon, PlayIcon, ReplayIcon } from '../ui/icons'

interface CallStageProps {
  videoRef: RefObject<HTMLVideoElement | null>
  overlayRef: RefObject<HTMLCanvasElement | null>
  running: boolean
  /** Đang phát clip: hiện nút phát/dừng trên video và thời gian bên dưới */
  clip: boolean
  paused: boolean
  ended: boolean
  onTogglePause: () => void
}

/** Giây thành dạng m:ss */
function formatClock(seconds: number) {
  const whole = Math.floor(Number.isFinite(seconds) ? seconds : 0)
  return `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, '0')}`
}

/** Khung hiện hình của cuộc gọi, có lớp canvas phủ lên để vẽ khung từng khuôn mặt. */
export default function CallStage({ videoRef, overlayRef, running, clip, paused, ended, onTogglePause }: CallStageProps) {
  const [time, setTime] = useState({ current: 0, duration: 0 })

  // thời gian của clip đi theo chính video
  useEffect(() => {
    const video = videoRef.current
    if (!running || !clip || !video) return
    const sync = () => setTime({ current: video.currentTime, duration: video.duration })
    sync()
    video.addEventListener('timeupdate', sync)
    video.addEventListener('loadedmetadata', sync)
    return () => {
      video.removeEventListener('timeupdate', sync)
      video.removeEventListener('loadedmetadata', sync)
    }
  }, [videoRef, running, clip])

  const showClip = running && clip
  const label = ended ? 'Phát lại' : paused ? 'Phát tiếp' : 'Tạm dừng'
  const progress = time.duration ? (time.current / time.duration) * 100 : 0

  return (
    <GlassCard tone="thin" className="p-2">
      {/* khung cố định: dọc 3:4 trên điện thoại (video quay màn hình cuộc gọi là dọc), 16:9 trên máy tính; video và canvas cùng thu kiểu object-contain nên khung mặt vẫn trùng khít khi có viền đen */}
      <div className="relative grid aspect-[3/4] place-items-center sm:aspect-video overflow-hidden rounded-[0.85rem] bg-black">
        {/* không dùng autoPlay: Chrome tự dừng video autoplay tắt tiếng khi cuộn khuất; useCallCheck tự gọi play() */}
        <video ref={videoRef} muted playsInline className={`absolute inset-0 h-full w-full object-contain ${running ? '' : 'hidden'}`} />
        <canvas ref={overlayRef} aria-hidden="true" className={`absolute inset-0 h-full w-full object-contain ${running ? '' : 'hidden'}`} />
        {!running && <p className="px-6 text-center text-sm text-white/70">Hình của cuộc gọi sẽ hiện ở đây</p>}
        {showClip && (
          <button
            type="button"
            onClick={onTogglePause}
            aria-label={label}
            title={label}
            className="absolute bottom-3 left-3 grid size-12 cursor-pointer place-items-center rounded-full bg-black/60 text-white backdrop-blur hover:bg-black/80 focus-visible:outline-2 focus-visible:outline-white"
          >
            {ended ? <ReplayIcon /> : paused ? <PlayIcon /> : <PauseIcon />}
          </button>
        )}
      </div>
      {showClip && (
        <div className="flex items-center gap-3 px-2 pt-2 text-sm tabular-nums">
          <span>{formatClock(time.current)}</span>
          <div
            role="progressbar"
            aria-label="Thời gian đã phát"
            aria-valuemin={0}
            aria-valuemax={Math.round(time.duration || 0)}
            aria-valuenow={Math.round(time.current)}
            className="h-1.5 flex-1 overflow-hidden rounded-full bg-line"
          >
            <div className="h-full rounded-full bg-accent" style={{ width: `${progress}%` }} />
          </div>
          <span className="text-secondary">{formatClock(time.duration)}</span>
        </div>
      )}
    </GlassCard>
  )
}
