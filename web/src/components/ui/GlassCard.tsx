import type { ElementType, HTMLAttributes } from 'react'

interface GlassCardProps extends HTMLAttributes<HTMLElement> {
  /** Thẻ HTML dùng để dựng, mặc định là div */
  as?: ElementType
  /** `strong` đặc hơn, dùng cho nội dung cần đọc (bảng, số liệu); `thin` cho khung và thanh điều khiển */
  tone?: 'strong' | 'thin'
}

export default function GlassCard({ as: Tag = 'div', tone = 'strong', className = '', ...props }: GlassCardProps) {
  return <Tag className={`${tone === 'strong' ? 'glass-strong' : 'glass'} ${className}`} {...props} />
}
