import { useCallback, useEffect, useRef, useState } from 'react'
import { config } from '../config'
import { checkAudio, checkFrame, checkText, reportFalseAlarm } from '../lib/api'
import { recordChunks } from '../lib/audioChunks'
import { drawFaces } from '../lib/drawFaces'
import { startRealtimeTranscription } from '../lib/realtimeTranscription'
import type { CallReading, CallStatus, Capture, TranscriptLine } from '../types/call'

const REALTIME_ON = 'Đang nghe lời nói theo thời gian thực (tiếng được gửi thẳng tới OpenAI để chuyển thành văn bản, không lưu lại)'
const CHUNKS_ON = 'Đang kiểm tra lời nói theo đoạn 5 giây (tiếng được gửi tới OpenAI để chuyển thành văn bản, không lưu lại)'
const IDLE: CallStatus = { kind: 'idle', text: 'Chưa kiểm tra' }
const ALERT_TEXT = 'CẢNH BÁO: khuôn mặt có thể bị làm giả. Hãy xác minh người gọi qua kênh khác.'
const SPEECH_ALERT_TEXT = 'CẢNH BÁO: người gọi yêu cầu chuyển tiền. Hãy xác minh qua kênh khác trước khi chuyển.'
const BOTH_ALERT_TEXT = 'CẢNH BÁO: khuôn mặt có thể bị làm giả và người gọi yêu cầu chuyển tiền. Đừng chuyển tiền trước khi xác minh qua kênh khác.'

/** Tiếng Việt chỉ dùng chữ Latin: chữ Hàn, Thái, Trung… là văn bản bịa từ đoạn tiếng ít lời */
const isLatin = (text: string) => !/(?!\p{Script=Latin})\p{L}/u.test(text)

/** Lời cảnh báo theo những gì đã thấy: khuôn mặt, lời nói, hoặc cả hai */
function alertText(face: boolean, speech: boolean) {
  return face && speech ? BOTH_ALERT_TEXT : face ? ALERT_TEXT : SPEECH_ALERT_TEXT
}

/** Dòng trạng thái khi chưa cảnh báo: nói rõ chỉ là về khuôn mặt, kèm số khung hình đã vượt ngưỡng */
function okText(reported: boolean, suspectSeen: number) {
  const base = reported ? 'Đã ghi nhận cảnh báo sai. Vẫn đang tiếp tục kiểm tra khuôn mặt.' : 'Khuôn mặt: chưa thấy dấu hiệu làm giả'
  return suspectSeen ? `${base} (${suspectSeen} khung hình vượt ngưỡng, xem ảnh bên dưới)` : base
}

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
  /** Đã cảnh báo trong lần kiểm tra này: giữ cảnh báo, không tự tắt khi điểm tụt xuống */
  const alertedRef = useRef(false)
  /** Đã nghe thấy yêu cầu chuyển tiền trong lần kiểm tra này: cũng giữ cảnh báo như khuôn mặt */
  const speechAlertRef = useRef(false)
  /** Số khung hình có mặt vượt ngưỡng trong lần kiểm tra này */
  const suspectSeenRef = useRef(0)
  const audioRef = useRef<MediaStream | null>(null)
  const [running, setRunning] = useState(false)
  /** Nguồn là clip (mới tạm dừng được); live stream thì không */
  const [clip, setClip] = useState(false)
  const [paused, setPaused] = useState(false)
  /** Clip đã phát hết (clip không lặp) */
  const [ended, setEnded] = useState(false)
  const [status, setStatus] = useState<CallStatus>(IDLE)
  const [reading, setReading] = useState<CallReading | null>(null)
  const [audioNote, setAudioNote] = useState('–')
  const [transcript, setTranscript] = useState<TranscriptLine[]>([])
  /** Câu đang nói dở (OpenAI Realtime gửi từng mẩu chữ) */
  const [partial, setPartial] = useState('')
  const lineIdRef = useRef(0)
  const [captures, setCaptures] = useState<Capture[]>([])
  const captureIdRef = useRef(0)
  const lastCaptureRef = useRef(0)

  const stop = useCallback(() => {
    setRunning(false)
    setClip(false)
    setPaused(false)
    setEnded(false)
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
      // clip tạm dừng: không chấm lại mãi một khung hình đứng yên, kẻo nó lấp đầy cửa sổ đếm
      if (busyRef.current || !video?.videoWidth || video.paused) return
      busyRef.current = true
      try {
        const grab = (grabRef.current ??= document.createElement('canvas'))
        const scale = Math.min(1, config.maxFrameWidth / video.videoWidth)
        grab.width = Math.round(video.videoWidth * scale)
        grab.height = Math.round(video.videoHeight * scale)
        grab.getContext('2d')!.drawImage(video, 0, 0, grab.width, grab.height)
        const frame = await new Promise<Blob | null>((resolve) => grab.toBlob(resolve, 'image/jpeg', config.frameJpegQuality))
        if (!frame) throw new Error('không chụp được khung hình')
        const result = await checkFrame(frame)
        if (!active) return
        if (result.max_score === null) {
          recentRef.current = []
          if (!alertedRef.current && !speechAlertRef.current) setStatus({ kind: 'problem', text: 'Không thấy khuôn mặt đủ lớn để kiểm tra' })
        } else {
          // Đếm khung hình vượt ngưỡng chứ không lấy trung bình: điểm của mô hình dồn sát 0 và 1,
          // nên một khung hình thấp kéo trung bình xuống dưới ngưỡng dù bốn khung hình còn lại đều vượt.
          // shortcut: gộp theo điểm cao nhất của cả khung hình, chưa theo dõi riêng từng người; nâng cấp khi cần biết ai bị nghi
          recentRef.current = [...recentRef.current, result.max_score].slice(-config.scoreWindow)
        }
        const recent = recentRef.current
        const suspectFrames = recent.filter((score) => score >= result.threshold).length
        const alert = suspectFrames >= config.alertFrames
        const overlay = overlayRef.current
        if (overlay) drawFaces(overlay, grab.width, grab.height, result, alert)
        // có khung đỏ: chụp khung hình kèm lớp khung mặt để xem lại
        const suspect = result.faces.some((face) => face.score >= result.threshold)
        if (suspect) suspectSeenRef.current += 1
        if (overlay && suspect && performance.now() - lastCaptureRef.current >= config.captureGapMs) {
          lastCaptureRef.current = performance.now()
          const shot = document.createElement('canvas')
          shot.width = grab.width
          shot.height = grab.height
          const context = shot.getContext('2d')!
          context.drawImage(grab, 0, 0)
          context.drawImage(overlay, 0, 0)
          const image = await new Promise<Blob | null>((resolve) => shot.toBlob(resolve, 'image/jpeg', 0.85))
          if (image && active) {
            const capture = { id: ++captureIdRef.current, time: new Date().toLocaleTimeString('vi-VN'), score: result.max_score!, threshold: result.threshold, url: URL.createObjectURL(image) }
            setCaptures((list) => {
              const next = [...list, capture]
              next.slice(0, -config.maxCaptures).forEach((old) => URL.revokeObjectURL(old.url))
              return next.slice(-config.maxCaptures)
            })
          }
        }
        setReading({ score: result.max_score, suspectFrames, threshold: result.threshold, faces: result.faces.length, latencyMs: result.latency_ms })
        if (alert) {
          alertedRef.current = true
          reportedRef.current = false
        }
        if (alertedRef.current || speechAlertRef.current) setStatus({ kind: 'alert', text: alertText(alertedRef.current, speechAlertRef.current) })
        else if (recent.length) setStatus({ kind: 'ok', text: okText(reportedRef.current, suspectSeenRef.current) })
      } catch (error) {
        // lỗi mạng thoáng qua không được che mất cảnh báo đang giữ
        if (active && !alertedRef.current && !speechAlertRef.current) setStatus({ kind: 'problem', text: `Lỗi khi chấm điểm: ${(error as Error).message}` })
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

  // Lời nói: ưu tiên OpenAI Realtime (chữ về theo từng từ trong lúc nói); không mở được hoặc rớt giữa chừng thì cắt đoạn 5 giây.
  useEffect(() => {
    const stream = audioRef.current
    const video = videoRef.current
    if (!running || !stream || !video) return
    let active = true
    let stopAudio = () => {}
    // clip thì chờ mở xong kết nối nghe rồi mới phát, để không mất câu đầu; cuộc gọi thật thì không chờ được
    const isClip = !video.srcObject
    if (isClip) video.pause()
    const resumeClip = () => {
      if (active && isClip && video.paused && !video.ended) void video.play()
    }

    /** Thêm một dòng lời thoại; có yêu cầu chuyển tiền thì tô đỏ và bật cảnh báo lời nói */
    const addLine = (text: string, flagged: boolean) => {
      const id = ++lineIdRef.current
      // giữ cả cuộc trò chuyện (vài trăm dòng mỗi giờ) để tải về được; chỉ nằm trong trình duyệt
      setTranscript((lines) => [...lines, { id, time: new Date().toLocaleTimeString('vi-VN'), text, flagged }])
      return id
    }
    const flag = (id: number | null, verifyRequired: boolean) => {
      if (!verifyRequired || !active) return
      if (id !== null) setTranscript((lines) => lines.map((line) => (line.id === id ? { ...line, flagged: true } : line)))
      speechAlertRef.current = true
      reportedRef.current = false
      setStatus({ kind: 'alert', text: alertText(alertedRef.current, true) })
    }

    const fallbackToChunks = () => {
      stopAudio()
      setPartial('')
      setAudioNote(CHUNKS_ON)
      stopAudio = recordChunks(stream, video, async (chunk) => {
        try {
          const result = await checkAudio(chunk)
          if (!active) return
          setAudioNote(result.llm_ok ? CHUNKS_ON : `${CHUNKS_ON} (LLM lỗi, tạm dùng từ khóa)`)
          flag(result.text ? addLine(result.text, false) : null, result.verify_required)
        } catch (error) {
          if (active) setAudioNote(`Chưa kiểm tra được lời nói: ${(error as Error).message}`)
        }
      })
    }

    // Mô hình nghe trực tiếp chỉ gửi từng mẩu chữ, không báo hết câu: tự cắt câu ở dấu câu hoặc khi ngừng nói
    let sentence = ''
    let pauseTimer = 0
    const endSentence = async () => {
      clearTimeout(pauseTimer)
      const text = sentence.trim()
      sentence = ''
      setPartial('')
      // dấu câu về muộn sau khi đã cắt câu (vd. "?" khi clip vừa hết): không thành một dòng riêng
      if (!active || !/[\p{L}\p{N}]/u.test(text)) return
      // hiện câu ngay, tô đỏ sau khi kiểm tra xong (thêm 1–2 giây cho LLM)
      const id = addLine(text, false)
      try {
        const result = await checkText(text)
        if (!active) return
        setAudioNote(result.llm_ok ? REALTIME_ON : `${REALTIME_ON} (LLM lỗi, tạm dùng từ khóa)`)
        flag(id, result.verify_required)
      } catch (error) {
        if (active) setAudioNote(`Chưa kiểm tra được lời nói: ${(error as Error).message}`)
      }
    }
    // clip hết giữa câu: không chờ thêm
    const onEnded = () => void endSentence()
    video.addEventListener('ended', onEnded)

    startRealtimeTranscription(stream.getAudioTracks()[0], {
      onDelta: (delta) => {
        // đã ép tiếng Việt mà đoạn ít lời vẫn có thể ra chữ Hàn/Thái: bỏ (server cũng lọc lại)
        if (!active || !isLatin(delta)) return
        sentence += delta
        setPartial(sentence.trim())
        clearTimeout(pauseTimer)
        if (/[.?!…]\s*$/.test(sentence) || sentence.length >= config.maxSentenceChars) void endSentence()
        else pauseTimer = window.setTimeout(() => void endSentence(), config.sentencePauseMs)
      },
      onFail: () => {
        if (active) fallbackToChunks()
      },
    })
      .then((realtime) => {
        if (!active) return realtime.close()
        setAudioNote(REALTIME_ON)
        resumeClip()
        // clip phát lại sau khi hết: track tiếng cũ đã kết thúc, đưa track mới vào cùng kết nối
        const onPlay = () => {
          if (stream.getAudioTracks()[0]?.readyState !== 'ended') return
          const track = (video as HTMLVideoElement & { captureStream(): MediaStream }).captureStream().getAudioTracks()[0]
          if (!track) return
          stream.getTracks().forEach((old) => stream.removeTrack(old))
          stream.addTrack(track)
          realtime.replaceTrack(track)
        }
        video.addEventListener('play', onPlay)
        stopAudio = () => {
          video.removeEventListener('play', onPlay)
          realtime.close()
        }
      })
      .catch(() => {
        if (!active) return
        fallbackToChunks()
        resumeClip()
      })

    return () => {
      active = false
      clearTimeout(pauseTimer)
      video.removeEventListener('ended', onEnded)
      stopAudio()
      setPartial('')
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
          video.loop = false // clip phát một lần; hết thì giữ nguyên kết quả, bấm "Phát lại" để xem lại
          video.muted = false // clip thì nghe được tiếng
        } else {
          // webcam phát lại tiếng sẽ gây hú; tab chia sẻ đã tự phát tiếng của nó
          video.muted = true
          video.srcObject = source
          // người dùng bấm "Dừng chia sẻ" của trình duyệt
          source.getVideoTracks()[0].addEventListener('ended', stop)
        }
        try {
          await video.play()
        } catch (error) {
          // trình duyệt chặn tự phát có tiếng: phát tắt tiếng, bấm nút phát/dừng sẽ bật lại tiếng
          if (video.muted || (error as DOMException).name !== 'NotAllowedError') throw error
          video.muted = true
          await video.play()
        }
        // clip: lấy tiếng từ chính thẻ video (captureStream chưa có trong kiểu của TypeScript)
        const heard = typeof source === 'string' ? (video as HTMLVideoElement & { captureStream(): MediaStream }).captureStream() : source
        const hasAudio = heard.getAudioTracks().length > 0
        audioRef.current = hasAudio ? new MediaStream(heard.getAudioTracks()) : null
        setAudioNote(hasAudio ? 'Đang mở kết nối nghe lời nói…' : 'Không có tiếng: chỉ đang kiểm tra hình')
      } catch (error) {
        setStatus({ kind: 'problem', text: `Không lấy được hình: ${(error as Error).message}` })
        return
      }
      recentRef.current = []
      reportedRef.current = false
      alertedRef.current = false
      speechAlertRef.current = false
      suspectSeenRef.current = 0
      setTranscript([])
      // ảnh của lần kiểm tra trước giữ tới khi bắt đầu lần mới
      setCaptures((list) => {
        list.forEach((old) => URL.revokeObjectURL(old.url))
        return []
      })
      setReading(null)
      setClip(!video.srcObject)
      setStatus({ kind: 'checking', text: 'Đang kiểm tra…' })
      setRunning(true)
    },
    [stop],
  )

  const startShare = useCallback(() => start(() => navigator.mediaDevices.getDisplayMedia({ video: true, audio: true })), [start])
  const startWebcam = useCallback(() => start(() => navigator.mediaDevices.getUserMedia({ video: true, audio: true })), [start])
  const startClip = useCallback((file: File) => start(async () => URL.createObjectURL(file)), [start])

  const togglePause = useCallback(() => {
    const video = videoRef.current
    if (!video) return
    video.muted = false // chỉ clip mới có nút này; người dùng đã bấm nên được phép phát có tiếng
    if (video.paused) void video.play()
    else video.pause()
  }, [])

  // nhãn nút đi theo sự kiện của chính video, kể cả khi trình duyệt tự dừng phát
  useEffect(() => {
    const video = videoRef.current
    if (!running || !video) return
    const sync = () => {
      setPaused(video.paused)
      setEnded(video.ended)
    }
    video.addEventListener('pause', sync)
    video.addEventListener('play', sync)
    video.addEventListener('ended', sync)
    return () => {
      video.removeEventListener('pause', sync)
      video.removeEventListener('play', sync)
      video.removeEventListener('ended', sync)
    }
  }, [running])

  /** Người dùng cho rằng cảnh báo sai: ghi nhận (chỉ gửi điểm, không gửi hình) và đếm lại từ đầu */
  const markFalseAlarm = useCallback(() => {
    const score = recentRef.current.at(-1) ?? null
    recentRef.current = []
    reportedRef.current = true
    speechAlertRef.current = false
    alertedRef.current = false // chỉ nút này (hoặc dừng kiểm tra) mới tắt được cảnh báo đang giữ
    const overlay = overlayRef.current
    overlay?.getContext('2d')?.clearRect(0, 0, overlay.width, overlay.height)
    setStatus({ kind: 'ok', text: okText(true, suspectSeenRef.current) })
    reportFalseAlarm(score).catch(() => setStatus({ kind: 'problem', text: 'Không gửi được báo cáo cảnh báo sai' }))
  }, [])

  return { videoRef, overlayRef, running, clip, paused, ended, togglePause, captures, status, reading, audioNote, transcript, partial, markFalseAlarm, startShare, startWebcam, startClip, stop }
}
