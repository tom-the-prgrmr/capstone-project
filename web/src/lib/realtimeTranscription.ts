import { getRealtimeToken } from './api'

const REALTIME_URL = 'https://api.openai.com/v1/realtime/calls'
const CONNECT_TIMEOUT_MS = 10_000

export interface RealtimeHandlers {
  /** Một mẩu chữ mới, gửi về ngay trong lúc đang nói */
  onDelta: (delta: string) => void
  /** Kết nối rớt giữa chừng */
  onFail: () => void
}

export interface RealtimeTranscription {
  /** Đổi nguồn tiếng mà không mở lại kết nối (clip phát lại thì track tiếng cũ đã kết thúc) */
  replaceTrack: (track: MediaStreamTrack) => void
  close: () => void
}

/**
 * Gửi tiếng liên tục tới OpenAI Realtime qua WebRTC, dùng khóa tạm thời do server cấp (khóa thật không ra khỏi server).
 * Với mô hình nghe trực tiếp (gpt-live-transcribe) chữ về theo từng từ; mô hình cũ thì gửi cả câu một lượt khi người nói ngừng.
 */
export async function startRealtimeTranscription(track: MediaStreamTrack, handlers: RealtimeHandlers): Promise<RealtimeTranscription> {
  const { value } = await getRealtimeToken()
  const peer = new RTCPeerConnection()
  const sender = peer.addTrack(track)
  const channel = peer.createDataChannel('oai-events')
  let ready = false
  channel.addEventListener('message', (event) => {
    const message = JSON.parse(event.data as string)
    if (message.type === 'conversation.item.input_audio_transcription.delta') handlers.onDelta(message.delta)
  })
  peer.addEventListener('connectionstatechange', () => {
    if (ready && (peer.connectionState === 'failed' || peer.connectionState === 'closed')) handlers.onFail()
  })
  try {
    await peer.setLocalDescription(await peer.createOffer())
    const response = await fetch(REALTIME_URL, {
      method: 'POST',
      body: peer.localDescription!.sdp,
      headers: { Authorization: `Bearer ${value}`, 'Content-Type': 'application/sdp' },
    })
    if (!response.ok) throw new Error(`OpenAI trả về ${response.status}`)
    await peer.setRemoteDescription({ type: 'answer', sdp: await response.text() })
    await new Promise<void>((resolve, reject) => {
      const timer = setTimeout(() => reject(new Error('không mở được kênh nhận chữ')), CONNECT_TIMEOUT_MS)
      channel.addEventListener('open', () => {
        clearTimeout(timer)
        resolve()
      })
    })
  } catch (error) {
    peer.close()
    throw error
  }
  ready = true
  return {
    replaceTrack: (next) => void sender.replaceTrack(next),
    close: () => {
      ready = false // tự đóng thì không tính là rớt
      peer.close()
    },
  }
}
