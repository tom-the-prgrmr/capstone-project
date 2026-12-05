import CallControls from '../components/call/CallControls'
import CallReadings from '../components/call/CallReadings'
import CallStage from '../components/call/CallStage'
import CallStatusBanner from '../components/call/CallStatusBanner'
import PageHeader from '../components/layout/PageHeader'
import { useCallCheck } from '../hooks/useCallCheck'

export default function CallPage() {
  const call = useCallCheck()

  return (
    <>
      <PageHeader
        title="Cuộc gọi"
        description="Chia sẻ tab hoặc màn hình có cuộc gọi. Mỗi giây một khung hình được gửi đi để chấm điểm; hình không được lưu lại."
      />
      <CallControls running={call.running} onShare={call.startShare} onWebcam={call.startWebcam} onClip={call.startClip} onStop={call.stop} />

      <div className="mt-5 grid items-start gap-4 lg:grid-cols-[1fr_19rem]">
        <CallStage videoRef={call.videoRef} overlayRef={call.overlayRef} running={call.running} />
        <div className="grid gap-4">
          <CallStatusBanner status={call.status} />
          <CallReadings reading={call.reading} audioNote={call.audioNote} />
        </div>
      </div>
    </>
  )
}
