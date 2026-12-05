import type { ReactNode } from 'react'
import GlassCard from './GlassCard'

interface DataTableProps {
  caption: string
  head: string[]
  rows: ReactNode[][]
  /** Dòng chữ hiện khi không có hàng nào */
  emptyText?: string
}

export default function DataTable({ caption, head, rows, emptyText = 'Chưa có kết quả.' }: DataTableProps) {
  return (
    <GlassCard className="overflow-x-auto px-5 py-4">
      <table className="w-full border-collapse text-sm">
        <caption className="mb-3 text-left text-base font-semibold">{caption}</caption>
        <thead>
          <tr className="border-b border-line text-left text-secondary">
            {head.map((cell) => (
              <th key={cell} scope="col" className="px-3 py-2 font-medium">
                {cell}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => (
            <tr key={index} className="border-b border-line last:border-0">
              {row.map((cell, column) => (
                <td key={column} className="px-3 py-2 tabular-nums">
                  {cell}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      {rows.length === 0 && <p className="mt-2 text-sm text-secondary">{emptyText}</p>}
    </GlassCard>
  )
}
