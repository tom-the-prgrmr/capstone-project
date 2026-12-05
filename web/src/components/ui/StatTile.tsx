import GlassCard from './GlassCard'

interface StatTileProps {
  label: string
  value: string
  note?: string
}

export default function StatTile({ label, value, note }: StatTileProps) {
  return (
    <GlassCard className="px-4 py-3.5">
      <p className="text-sm text-secondary">{label}</p>
      <p className="mt-1 text-2xl font-semibold tabular-nums">{value}</p>
      {note && <p className="mt-1 text-xs text-secondary">{note}</p>}
    </GlassCard>
  )
}
