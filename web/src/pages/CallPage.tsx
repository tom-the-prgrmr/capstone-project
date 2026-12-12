import CallCaptures from '../components/call/CallCaptures'
import CallControls from '../components/call/CallControls'
import CallReadings from '../components/call/CallReadings'
import CallStage from '../components/call/CallStage'
import CallTranscript from '../components/call/CallTranscript'
import CallStatusBanner from '../components/call/CallStatusBanner'
import PageHeader from '../components/layout/PageHeader'
import { useCallCheck } from '../hooks/useCallCheck'
import { useSharedClip } from '../hooks/useSharedClip'

// điện thoại không chia sẻ được màn hình của app khác (không có getDisplayMedia)
const canShareScreen = typeof navigator !== 'undefined' && Boolean(navigator.mediaDevices?.getDisplayMedia)

export default function CallPage() {
  const call = useCallCheck()
  // video chia sẻ từ thư viện ảnh vào app đã cài (Android)
  useSharedClip(call.startClip)

  return (
    <>
      <PageHeader
        title="Cuộc gọi"
        description={
          canShareScreen
            ? 'Chia sẻ tab hoặc màn hình có cuộc gọi. Mỗi giây ba khung hình được gửi đi để chấm điểm; hình không được lưu lại. Tiếng của cuộc gọi được chuyển thành văn bản để phát hiện yêu cầu chuyển tiền.'
            : 'Trên điện thoại: quay màn hình cuộc gọi bằng tính năng có sẵn của máy, rồi chọn video đó để kiểm tra trước khi chuyển tiền. Hình không được lưu lại.'
        }
      />
      <CallControls running={call.running} canShareScreen={canShareScreen} onShare={call.startShare} onWebcam={call.startWebcam} onClip={call.startClip} onStop={call.stop} />

      {/* điện thoại: cảnh báo ngay dưới hàng nút, không phải cuộn qua video mới thấy; máy tính: cột bên phải */}
      <div className="mt-5 grid items-start gap-4 [grid-template-areas:'banner'_'stage'_'captures'_'transcript'_'readings'] lg:grid-cols-[1fr_19rem] lg:grid-rows-[auto_1fr_auto_auto] lg:[grid-template-areas:'stage_banner'_'stage_readings'_'captures_.'_'transcript_.']">
        <div className="[grid-area:stage]">
          <CallStage
            videoRef={call.videoRef}
            overlayRef={call.overlayRef}
            running={call.running}
            clip={call.clip}
            paused={call.paused}
            ended={call.ended}
            onTogglePause={call.togglePause}
          />
        </div>
        <div className="min-w-0 [grid-area:captures]">
          <CallCaptures captures={call.captures} />
        </div>
        <div className="[grid-area:transcript]">
          <CallTranscript lines={call.transcript} partial={call.partial} />
        </div>
        <div className="[grid-area:banner]">
          <CallStatusBanner status={call.status} onFalseAlarm={call.markFalseAlarm} />
        </div>
        <div className="[grid-area:readings]">
          <CallReadings reading={call.reading} audioNote={call.audioNote} />
        </div>
      </div>
    </>
  )
}
