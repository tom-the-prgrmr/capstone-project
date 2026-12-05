import type { ReactElement } from 'react'
import CallPage from './pages/CallPage'
import EvaluationPage from './pages/EvaluationPage'
import MonitoringPage from './pages/MonitoringPage'

export interface AppRoute {
  path: string
  /** Tên hiện trên thanh điều hướng */
  label: string
  element: ReactElement
}

/** Một nơi duy nhất khai báo các trang: router và thanh điều hướng cùng đọc từ đây. */
export const routes: AppRoute[] = [
  { path: '/', label: 'Cuộc gọi', element: <CallPage /> },
  { path: '/evaluation', label: 'Đánh giá', element: <EvaluationPage /> },
  { path: '/monitoring', label: 'Giám sát', element: <MonitoringPage /> },
]
