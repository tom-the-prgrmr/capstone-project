import PageHeader from '../components/layout/PageHeader'
import DataTable from '../components/ui/DataTable'
import LoadState from '../components/ui/LoadState'
import { useFetch } from '../hooks/useFetch'
import { getResults } from '../lib/api'
import type { EvaluationRun } from '../lib/api'
import { formatCount, formatMinutes, formatPercent, formatScore } from '../lib/format'

const MODE_LABEL: Record<string, string> = {
  frozen: 'Baseline: thân mạng đóng băng',
  finetune: 'Fine-tune: học cả mạng',
  finetune_aug: 'Fine-tune + augmentation kiểu video call',
}

function conditionLabel(run: EvaluationRun) {
  const parts = []
  if (run.degrade) {
    const [side, quality] = run.degrade.split(',')
    parts.push(`thu nhỏ ${side} px, JPEG ${quality}`)
  }
  if (run.recrop) parts.push('tìm mặt rồi cắt lại')
  return parts.join(' + ') || 'bản gốc'
}

export default function EvaluationPage() {
  const { data, error, loading } = useFetch(getResults)

  return (
    <>
      <PageHeader
        title="Đánh giá"
        description="Kết quả các lần train và chấm điểm, đọc từ thư mục results. Các lần chạy dùng cùng dữ liệu và cùng seed, mỗi lần chỉ đổi một yếu tố."
      />
      <LoadState loading={loading} error={error} what="kết quả" />
      {data && (
        <div className="grid gap-5">
          <DataTable
            caption="Các lần train (chấm trên 5.000 ảnh validation sau mỗi vòng học)"
            head={['Lần chạy', 'Ảnh train', 'Số vòng', 'Vòng tốt nhất', 'AUC', 'Bắt ảnh giả khi báo nhầm 1%', 'Thời gian train', 'GPU nóng nhất']}
            rows={data.training.map((run) => [
              MODE_LABEL[run.name] ?? run.name,
              formatCount(run.train_size),
              run.epochs,
              run.best.epoch,
              formatScore(run.best.auc),
              formatPercent(run.best.tpr_at_fpr_1pct),
              formatMinutes(run.train_seconds),
              run.max_gpu_celsius ? `${run.max_gpu_celsius}°C` : 'không ghi',
            ])}
          />
          <DataTable
            caption="Chấm trên toàn bộ tập (đã loại ảnh trùng với tập train)"
            head={['Mô hình', 'Tập', 'Điều kiện', 'Số ảnh', 'AUC', 'Bắt ảnh giả khi báo nhầm 1%', 'Ngưỡng cảnh báo', 'Báo nhầm tại ngưỡng', 'Bắt ảnh giả tại ngưỡng']}
            rows={data.evaluation.map((run) => [
              MODE_LABEL[run.name] ?? run.name,
              run.split,
              conditionLabel(run),
              formatCount(run.images),
              formatScore(run.auc),
              formatPercent(run.tpr_at_fpr_1pct),
              run.threshold === undefined ? '–' : formatScore(run.threshold),
              run.fpr_at_threshold === undefined ? '–' : formatPercent(run.fpr_at_threshold),
              run.tpr_at_threshold === undefined ? '–' : formatPercent(run.tpr_at_threshold),
            ])}
          />
        </div>
      )}
    </>
  )
}
