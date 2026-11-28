import type { PlayerStats as Stats } from '../../api/types'
import { Card } from '../ui'

const STAT_LABELS: { key: keyof Stats; label: string }[] = [
  { key: 'goals', label: 'Голы' },
  { key: 'assists', label: 'Передачи' },
  { key: 'yellow_cards', label: 'Жёлтые карточки' },
  { key: 'red_cards', label: 'Красные карточки' },
]

// Статистика игрока плитками. Цифры считает сервер по событиям матчей.
// stats может прийти позже остальных полей — тогда прочерк, а не ноль:
// ноль означал бы «не забил ни разу», а мы этого ещё не знаем.
export function PlayerStats({ stats }: { stats: Stats | undefined }) {
  return (
    <dl className="stat-grid">
      {STAT_LABELS.map(({ key, label }) => (
        <Card key={key} className="stat-tile">
          <dt>{label}</dt>
          <dd>{stats ? stats[key] : '—'}</dd>
        </Card>
      ))}
    </dl>
  )
}
