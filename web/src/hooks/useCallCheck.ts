import { useCallback, useEffect, useRef, useState } from 'react'
import { config } from '../config'
import { checkFrame } from '../lib/api'
import { drawFaces } from '../lib/drawFaces'
import type { CallReading, CallStatus } from '../types/call'

const IDLE: CallStatus = { kind: 'idle', text: 'Chưa kiểm tra' }
const ALERT_TEXT = 'CẢNH BÁO: khuôn mặt có dấu hiệu bị làm giả. Hãy xác minh người gọi qua kênh khác. Vùng tô đỏ là nơi mô hình dựa vào nhiều nhất, không phải bằng chứng.'

/**
 * Lấy hình từ một nguồn (chia sẻ màn hình, webcam hoặc clip), mỗi giây gửi một khung hình
 * đi chấm điểm và giữ trạng thái cảnh báo. Gắn `videoRef` và `overlayRef` vào thẻ video và canvas.
 */
export function useCallCheck() {
  const videoRef = useRef<HTMLVideoElement>(null)
  const overlayRef = useRef<HTMLCanvasElement>(null)
  const grabRef = useRef<HTMLCanvasElement | null>(null)
  const recentRef = useRef<number[]>([])
  const busyRef = useRef(false)
  const [running, setRunning] = useState(false)
  const [status, setStatus] = useState<CallStatus>(IDLE)
  const [reading, setReading] = useState<CallReading | null>(null)
  const [audioNote, setAudioNote] = useState('–')

  const stop = useCallback(() => {
    setRunning(false)
    setStatus(IDLE)
    const video = videoRef.current
    if (video) {
      if (video.srcObject instanceof MediaStream) video.srcObject.getTracks().forEach((track) => track.stop())
      video.srcObject = null
      if (video.src) {
        URL.revokeObjectURL(video.src)
        video.removeAttribute('src')
        video.load()
      }
    }
    const overlay = overlayRef.current
    overlay?.getContext('2d')?.clearRect(0, 0, overlay.width, overlay.height)
  }, [])

  // rời trang thì ngừng chia sẻ và tắt camera
  useEffect(() => stop, [stop])

  useEffect(() => {
    if (!running) return
    let active = true

    const tick = async () => {
      const video = videoRef.current
      if (busyRef.current || !video?.videoWidth) return
      busyRef.current = true
      try {
        const grab = (grabRef.current ??= document.createElement('canvas'))
        const scale = Math.min(1, config.maxFrameWidth / video.videoWidth)
        grab.width = Math.round(video.videoWidth * scale)
        grab.height = Math.round(video.videoHeight * scale)
        grab.getContext('2d')!.drawImage(video, 0, 0, grab.width, grab.height)
        const frame = await new Promise<Blob | null>((resolve) => grab.toBlob(resolve, 'image/jpeg', 0.9))
        if (!frame) throw new Error('không chụp được khung hình')
        const result = await checkFrame(frame)
        if (!active) return
        if (result.max_score === null) {
          recentRef.current = []
          setStatus({ kind: 'problem', text: 'Không thấy khuôn mặt đủ lớn để kiểm tra' })
        } else {
          // shortcut: gộp theo điểm cao nhất của cả khung hình, chưa theo dõi riêng từng người; nâng cấp khi cần biết ai bị nghi
          recentRef.current = [...recentRef.current, result.max_score].slice(-config.scoreWindow)
        }
        const recent = recentRef.current
        const mean = recent.length ? recent.reduce((a, b) => a + b, 0) / recent.length : null
        const alert = mean !== null && mean >= result.threshold
        if (overlayRef.current) drawFaces(overlayRef.current, grab.width, grab.height, result, alert)
        setReading({ mean, threshold: result.threshold, faces: result.faces.length, latencyMs: result.latency_ms })
        if (mean !== null) {
          setStatus(alert ? { kind: 'alert', text: ALERT_TEXT } : { kind: 'ok', text: 'Chưa thấy dấu hiệu làm giả' })
        }
      } catch (error) {
        if (active) setStatus({ kind: 'problem', text: `Lỗi khi chấm điểm: ${(error as Error).message}` })
      } finally {
        busyRef.current = false
      }
    }

    const timer = setInterval(tick, config.frameIntervalMs)
    return () => {
      active = false
      clearInterval(timer)
    }
  }, [running])

  const start = useCallback(
    async (getSource: () => Promise<MediaStream | string>) => {
      stop()
      const video = videoRef.current!
      try {
        const source = await getSource()
        if (typeof source === 'string') {
          video.src = source
          video.loop = true
          setAudioNote('Clip phát lại: chỉ đang kiểm tra hình')
        } else {
          video.srcObject = source
          setAudioNote(
            source.getAudioTracks().length > 0 ? 'Có tiếng (phần kiểm tra lời nói chưa bật)' : 'Không có tiếng: chỉ đang kiểm tra hình',
          )
          // người dùng bấm "Dừng chia sẻ" của trình duyệt
          source.getVideoTracks()[0].addEventListener('ended', stop)
        }
        await video.play()
      } catch (error) {
        setStatus({ kind: 'problem', text: `Không lấy được hình: ${(error as Error).message}` })
        return
      }
      recentRef.current = []
      setReading(null)
      setStatus({ kind: 'checking', text: 'Đang kiểm tra…' })
      setRunning(true)
    },
    [stop],
  )

  const startShare = useCallback(() => start(() => navigator.mediaDevices.getDisplayMedia({ video: true, audio: true })), [start])
  const startWebcam = useCallback(() => start(() => navigator.mediaDevices.getUserMedia({ video: true })), [start])
  const startClip = useCallback((file: File) => start(async () => URL.createObjectURL(file)), [start])

  return { videoRef, overlayRef, running, status, reading, audioNote, startShare, startWebcam, startClip, stop }
}
