// Подписи фэнтези: за что очки, позиции игроков, дедлайн тура.
// Журнал очков (components/fantasy-rating) берёт подписи причин отсюда же,
// чтобы «Жёлтая» на одном экране не стала «жёлтой карточкой» на другом.

import type { PointsReason } from '../../api/types'

export const REASON_LABELS: Record<PointsReason, string> = {
  goal: 'Гол',
  assist: 'Передача',
  played: 'Сыграл матч',
  yellow_card: 'Жёлтая',
  red_card: 'Красная',
  own_goal: 'Автогол',
}

// Порядок строк в таблице очков: сначала то, за что дают, потом то, за что снимают.
export const REASON_ORDER: PointsReason[] = ['goal', 'assist', 'played', 'yellow_card', 'red_card', 'own_goal']

// Неизвестный код позиции показываем как есть — новая позиция в базе не сломает экран.
const POSITION_LABELS: Record<string, string> = {
  GK: 'вратарь',
  DEF: 'защитник',
  MID: 'полузащитник',
  FWD: 'нападающий',
}

export function positionLabel(position: string | null): string | null {
  if (!position) return null
  return POSITION_LABELS[position] ?? position
}

// «+4», «−1», «0» — со знаком, минус типографский
export function formatPoints(points: number): string {
  if (points > 0) return `+${points}`
  if (points < 0) return `−${Math.abs(points)}`
  return '0'
}

// «14 ноября в 18:00» — в часовом поясе зрителя
const deadlineFormat = new Intl.DateTimeFormat('ru-RU', {
  day: 'numeric',
  month: 'long',
  hour: '2-digit',
  minute: '2-digit',
})

export function formatDeadline(iso: string): string {
  return deadlineFormat.format(new Date(iso))
}
