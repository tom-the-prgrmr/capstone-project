import type { FrameResult } from './api'
import { formatScore } from './format'

/** Vẽ heatmap Grad-CAM lên hình vuông (x, y, cạnh size): vùng càng đáng ngờ càng đỏ và càng đậm. */
function drawHeatmap(context: CanvasRenderingContext2D, heatmap: number[][], x: number, y: number, size: number) {
  const cells = heatmap.length
  const small = document.createElement('canvas')
  small.width = small.height = cells
  const pixels = new ImageData(cells, cells)
  heatmap.flat().forEach((value, i) => pixels.data.set([255, Math.round(200 * (1 - value)), 0, Math.round(170 * value)], i * 4))
  small.getContext('2d')!.putImageData(pixels, 0, 0)
  context.imageSmoothingEnabled = true // phóng 7×7 lên cho mượt
  context.drawImage(small, x, y, size, size)
}

/** Vẽ khung và điểm của từng khuôn mặt lên canvas phủ trên video; khi đang cảnh báo thì vẽ thêm heatmap. */
export function drawFaces(canvas: HTMLCanvasElement, width: number, height: number, result: FrameResult, showHeatmap: boolean) {
  canvas.width = width
  canvas.height = height
  const context = canvas.getContext('2d')!
  context.lineWidth = 3
  context.font = 'bold 18px system-ui'
  for (const face of result.faces) {
    const [x, y, w, h] = face.box
    if (showHeatmap && face.heatmap) drawHeatmap(context, face.heatmap, x + w / 2 - h, y + h / 2 - h, 2 * h)
    const color = face.score >= result.threshold ? '#ff5252' : '#69f0ae'
    context.strokeStyle = color
    context.strokeRect(x, y, w, h)
    context.fillStyle = color
    context.fillText(formatScore(face.score, 2), x, Math.max(18, y - 6))
  }
}
