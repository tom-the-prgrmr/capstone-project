import type { ButtonHTMLAttributes } from 'react'

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  /** `primary` cho hành động chính của trang, mỗi trang chỉ một nút */
  variant?: 'glass' | 'primary'
}

export default function Button({ variant = 'glass', className = '', type = 'button', ...props }: ButtonProps) {
  return <button type={type} className={`btn ${variant === 'primary' ? 'btn-primary' : ''} ${className}`} {...props} />
}
