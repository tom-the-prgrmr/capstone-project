import { Link } from 'react-router'
import PageHeader from '../components/layout/PageHeader'

export default function NotFoundPage() {
  return (
    <>
      <PageHeader title="Không có trang này" description="Đường dẫn bạn mở không khớp với trang nào." />
      <Link to="/" className="btn">
        Về trang Cuộc gọi
      </Link>
    </>
  )
}
