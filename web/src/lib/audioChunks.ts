import { config } from '../config'

type CapturableVideo = HTMLVideoElement & { captureStream(): MediaStream }

/**
 * Cách dự phòng khi không mở được OpenAI Realtime: cắt tiếng thành từng đoạn, mỗi đoạn là một file hoàn chỉnh
 * (ghi xong thì dừng rồi ghi đoạn mới). Trả về hàm dừng ghi.
 */
export function recordChunks(stream: MediaStream, video: HTMLVideoElement, onChunk: (chunk: Blob) => void): () => void {
  let active = true
  let timer = 0
  let recorder: MediaRecorder
  let chunkStart = 0

  const record = () => {
    recorder = new MediaRecorder(stream)
    chunkStart = performance.now()
    recorder.ondataavailable = (event) => {
      // đoạn quá ngắn (thường là đoạn cuối khi clip hết) hay bị chuyển thành văn bản bịa, như chữ Thái
      // shortcut: tính cả thời gian tạm dừng clip vào độ dài đoạn; nâng cấp nếu đoạn ngắn vẫn lọt qua
      if (active && event.data.size > 0 && performance.now() - chunkStart >= config.minAudioChunkMs) onChunk(event.data)
    }
    recorder.onstop = () => {
      if (active && !video.ended) record()
    }
    recorder.start()
    timer = window.setTimeout(() => recorder.stop(), config.audioChunkMs)
  }

  // clip tạm dừng: ngừng ghi để không gửi đoạn im lặng đi chuyển thành văn bản
  const onPause = () => {
    clearTimeout(timer)
    if (recorder.state === 'recording') recorder.pause()
  }
  const onPlay = () => {
    // phát lại sau khi clip hết: track tiếng cũ không ghi được nữa (MediaRecorder báo NotSupportedError), lấy track mới
    if (recorder.state === 'inactive') {
      stream = new MediaStream((video as CapturableVideo).captureStream().getAudioTracks())
      return record()
    }
    if (recorder.state !== 'paused') return
    recorder.resume()
    timer = window.setTimeout(() => recorder.stop(), config.audioChunkMs)
  }
  // clip hết: gửi nốt đoạn tiếng cuối thay vì để nó nằm mãi ở trạng thái tạm dừng
  const onEnded = () => {
    clearTimeout(timer)
    if (recorder.state !== 'inactive') recorder.stop()
  }
  video.addEventListener('pause', onPause)
  video.addEventListener('play', onPlay)
  video.addEventListener('ended', onEnded)

  record()
  return () => {
    active = false
    video.removeEventListener('pause', onPause)
    video.removeEventListener('play', onPlay)
    video.removeEventListener('ended', onEnded)
    clearTimeout(timer)
    if (recorder.state !== 'inactive') recorder.stop()
  }
}
