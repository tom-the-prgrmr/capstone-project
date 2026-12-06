import type { CallStatus, StatusKind } from '../../types/call'
import { CheckIcon, ClockIcon, WarningIcon } from '../ui/icons'

const STYLE: Record<StatusKind, string> = {
  idle: 'glass-strong',
  checking: 'glass-strong',
  problem: 'glass-strong',
  ok: 'glass-strong',
  // cảnh báo dùng nền đặc, không dùng kính, để không ai đọc sót
  alert: 'rounded-[1.25rem] bg-alert text-white shadow-lg',
}

function StatusIcon({ kind }: { kind: StatusKind }) {
  if (kind === 'alert' || kind === 'problem') return <WarningIcon />
  if (kind === 'ok') return <CheckIcon className="text-good" />
  return <ClockIcon className="text-secondary" />
}

/** Dòng kết luận hiện tại; trình đọc màn hình được báo ngay khi nó đổi. */
export default function CallStatusBanner({ status, onFalseAlarm }: { status: CallStatus; onFalseAlarm: () => void }) {
  return (
    <div role="status" aria-live="assertive" className={`flex items-start gap-3 px-4 py-3.5 font-semibold ${STYLE[status.kind]}`}>
      <span className="mt-0.5 shrink-0">
        <StatusIcon kind={status.kind} />
      </span>
      <div>
        {status.text}
        {status.kind === 'alert' && (
          <button
            type="button"
            onClick={onFalseAlarm}
            className="mt-2 block min-h-11 cursor-pointer rounded-xl border border-white/70 px-3 text-sm hover:bg-white/15 focus-visible:outline-2 focus-visible:outline-white"
          >
            Cảnh báo sai
          </button>
        )}
      </div>
    </div>
  )
}
