import { useCallback, useEffect, useRef, useState } from 'react'
import { config } from '../config'
import { checkAudio, checkFrame, reportFalseAlarm } from '../lib/api'
import type { AudioResult } from '../lib/api'
import { drawFaces } from '../lib/drawFaces'
import type { CallReading, CallStatus, TranscriptLine } from '../types/call'

const AUDIO_ON = 'Đang kiểm tra lời nói (tiếng được gửi tới OpenAI để chuyển thành văn bản, không lưu lại)'
const IDLE: CallStatus = { kind: 'idle', text: 'Chưa kiểm tra' }
const ALERT_TEXT = 'CẢNH BÁO: khuôn mặt có dấu hiệu bị làm giả. Cuộc gọi không bị ngắt; hãy xác minh người gọi qua kênh khác. Vùng tô đỏ là nơi mô hình dựa vào nhiều nhất, không phải bằng chứng.'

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
  /** Người dùng vừa báo cảnh báo sai: giữ lời xác nhận cho tới lần cảnh báo sau */
  const reportedRef = useRef(false)
  const audioRef = useRef<MediaStream | null>(null)
  const [running, setRunning] = useState(false)
  const [status, setStatus] = useState<CallStatus>(IDLE)
  const [reading, setReading] = useState<CallReading | null>(null)
  const [audioNote, setAudioNote] = useState('–')
  /** Đoạn lời nói gần nhất có yêu cầu chuyển tiền; khác null thì hộp thoại xác minh đang mở */
  const [transcript, setTranscript] = useState<TranscriptLine[]>([])
  const [verification, setVerification] = useState<AudioResult | null>(null)

  const stop = useCallback(() => {
    setRunning(false)
    setStatus(IDLE)
    audioRef.current = null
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
          // Đếm khung hình vượt ngưỡng chứ không lấy trung bình: điểm của mô hình dồn sát 0 và 1,
          // nên một khung hình thấp kéo trung bình xuống dưới ngưỡng dù bốn khung hình còn lại đều vượt.
          // shortcut: gộp theo điểm cao nhất của cả khung hình, chưa theo dõi riêng từng người; nâng cấp khi cần biết ai bị nghi
          recentRef.current = [...recentRef.current, result.max_score].slice(-config.scoreWindow)
        }
        const recent = recentRef.current
        const suspectFrames = recent.filter((score) => score >= result.threshold).length
        const alert = suspectFrames >= config.alertFrames
        if (overlayRef.current) drawFaces(overlayRef.current, grab.width, grab.height, result, alert)
        setReading({ score: result.max_score, suspectFrames, threshold: result.threshold, faces: result.faces.length, latencyMs: result.latency_ms })
        if (recent.length) {
          if (alert) reportedRef.current = false
          const okText = reportedRef.current ? 'Đã ghi nhận cảnh báo sai. Vẫn đang tiếp tục kiểm tra.' : 'Chưa thấy dấu hiệu làm giả'
          setStatus(alert ? { kind: 'alert', text: ALERT_TEXT } : { kind: 'ok', text: okText })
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

  // Cắt tiếng thành từng đoạn, mỗi đoạn là một file hoàn chỉnh (ghi xong thì dừng rồi ghi đoạn mới), gửi đi kiểm tra lời nói.
  useEffect(() => {
    const stream = audioRef.current
    if (!running || !stream) return
    let active = true
    let timer = 0
    let recorder: MediaRecorder

    const record = () => {
      recorder = new MediaRecorder(stream)
      recorder.ondataavailable = async (event) => {
        if (!active || event.data.size === 0) return
        try {
          const result = await checkAudio(event.data)
          if (!active) return
          setAudioNote(result.llm_ok ? AUDIO_ON : `${AUDIO_ON} (LLM lỗi, tạm dùng từ khóa)`)
          if (result.text) {
            const line = { time: new Date().toLocaleTimeString('vi-VN'), text: result.text, flagged: result.verify_required }
            setTranscript((lines) => [...lines, line].slice(-config.transcriptLines))
          }
          if (result.verify_required) setVerification(result)
        } catch (error) {
          if (active) setAudioNote(`Chưa kiểm tra được lời nói: ${(error as Error).message}`)
        }
      }
      recorder.onstop = () => {
        if (active) record()
      }
      recorder.start()
      timer = window.setTimeout(() => recorder.stop(), config.audioChunkMs)
    }

    record()
    return () => {
      active = false
      clearTimeout(timer)
      if (recorder.state !== 'inactive') recorder.stop()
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
        } else {
          video.srcObject = source
          // người dùng bấm "Dừng chia sẻ" của trình duyệt
          source.getVideoTracks()[0].addEventListener('ended', stop)
        }
        await video.play()
        // clip: lấy tiếng từ chính thẻ video (captureStream chưa có trong kiểu của TypeScript)
        const heard = typeof source === 'string' ? (video as HTMLVideoElement & { captureStream(): MediaStream }).captureStream() : source
        const hasAudio = heard.getAudioTracks().length > 0
        audioRef.current = hasAudio ? new MediaStream(heard.getAudioTracks()) : null
        setAudioNote(hasAudio ? AUDIO_ON : 'Không có tiếng: chỉ đang kiểm tra hình')
      } catch (error) {
        setStatus({ kind: 'problem', text: `Không lấy được hình: ${(error as Error).message}` })
        return
      }
      recentRef.current = []
      reportedRef.current = false
      setTranscript([])
      setReading(null)
      setStatus({ kind: 'checking', text: 'Đang kiểm tra…' })
      setRunning(true)
    },
    [stop],
  )

  const startShare = useCallback(() => start(() => navigator.mediaDevices.getDisplayMedia({ video: true, audio: true })), [start])
  const startWebcam = useCallback(() => start(() => navigator.mediaDevices.getUserMedia({ video: true })), [start])
  const startClip = useCallback((file: File) => start(async () => URL.createObjectURL(file)), [start])

  const dismissVerification = useCallback(() => setVerification(null), [])

  /** Người dùng cho rằng cảnh báo sai: ghi nhận (chỉ gửi điểm, không gửi hình) và đếm lại từ đầu */
  const markFalseAlarm = useCallback(() => {
    const score = recentRef.current.at(-1) ?? null
    recentRef.current = []
    reportedRef.current = true
    const overlay = overlayRef.current
    overlay?.getContext('2d')?.clearRect(0, 0, overlay.width, overlay.height)
    setStatus({ kind: 'ok', text: 'Đã ghi nhận cảnh báo sai. Vẫn đang tiếp tục kiểm tra.' })
    reportFalseAlarm(score).catch(() => setStatus({ kind: 'problem', text: 'Không gửi được báo cáo cảnh báo sai' }))
  }, [])

  return { videoRef, overlayRef, running, status, reading, audioNote, transcript, verification, dismissVerification, markFalseAlarm, startShare, startWebcam, startClip, stop }
}
