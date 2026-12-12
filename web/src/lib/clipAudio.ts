type CapturableVideo = HTMLVideoElement & { captureStream?: () => MediaStream }

const webAudioStreams = new WeakMap<HTMLVideoElement, MediaStream>()

/**
 * Tiếng của clip đang phát trong thẻ video, để chuyển thành văn bản.
 * Chrome có captureStream (mỗi lần phát lại sau khi hết phải lấy track mới). Safari trên iPhone không có:
 * lấy qua Web Audio, mỗi thẻ video chỉ nối được một lần nên giữ lại luồng đã tạo.
 */
export function clipAudioStream(video: HTMLVideoElement): MediaStream {
  const capture = (video as CapturableVideo).captureStream
  if (capture) return new MediaStream(capture.call(video).getAudioTracks())
  let stream = webAudioStreams.get(video)
  if (!stream) {
    const context = new AudioContext()
    const source = context.createMediaElementSource(video)
    const destination = context.createMediaStreamDestination()
    source.connect(destination)
    source.connect(context.destination) // vẫn phát ra loa
    stream = destination.stream
    webAudioStreams.set(video, stream)
    void context.resume() // Safari tạo AudioContext ở trạng thái tạm dừng
  }
  return stream
}
