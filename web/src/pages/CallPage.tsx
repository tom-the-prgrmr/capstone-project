import CallControls from '../components/call/CallControls'
import CallReadings from '../components/call/CallReadings'
import CallStage from '../components/call/CallStage'
import CallTranscript from '../components/call/CallTranscript'
import CallStatusBanner from '../components/call/CallStatusBanner'
import VerifyDialog from '../components/call/VerifyDialog'
import PageHeader from '../components/layout/PageHeader'
import { useCallCheck } from '../hooks/useCallCheck'

export default function CallPage() {
  const call = useCallCheck()

  return (
    <>
      <PageHeader
        title="Cuộc gọi"
        description="Chia sẻ tab hoặc màn hình có cuộc gọi. Mỗi giây một khung hình được gửi đi để chấm điểm; hình không được lưu lại. Tiếng của cuộc gọi được chuyển thành văn bản để phát hiện yêu cầu chuyển tiền."
      />
      <CallControls running={call.running} onShare={call.startShare} onWebcam={call.startWebcam} onClip={call.startClip} onStop={call.stop} />

      <div className="mt-5 grid items-start gap-4 lg:grid-cols-[1fr_19rem]">
        <div className="grid gap-4">
          <CallStage videoRef={call.videoRef} overlayRef={call.overlayRef} running={call.running} />
          <CallTranscript lines={call.transcript} />
        </div>
        <div className="grid gap-4">
          <CallStatusBanner status={call.status} onFalseAlarm={call.markFalseAlarm} />
          <CallReadings reading={call.reading} audioNote={call.audioNote} />
        </div>
      </div>
      <VerifyDialog request={call.verification} onClose={call.dismissVerification} />
    </>
  )
}
