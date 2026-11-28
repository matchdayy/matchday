import type { ReactNode } from 'react'
import type { MatchStatus, Tournament } from '../../api/types'

// Оттенок метки. Названия совпадают со статусами матча, чтобы у матча и турнира
// одинаковые по смыслу метки выглядели одинаково: «Идёт» — оранжевая, «Завершён» — серая.
export type BadgeTone = MatchStatus

type Props = {
  tone: BadgeTone
  children: ReactNode
}

export function StatusBadge({ tone, children }: Props) {
  return <span className={`badge badge--${tone}`}>{children}</span>
}

export const MATCH_STATUS_LABELS: Record<MatchStatus, string> = {
  scheduled: 'Запланирован',
  live: 'Идёт',
  paused: 'Перерыв',
  finished: 'Завершён',
  cancelled: 'Отменён',
}

export function MatchStatusBadge({ status }: { status: MatchStatus }) {
  return <StatusBadge tone={status}>{MATCH_STATUS_LABELS[status]}</StatusBadge>
}

type TournamentStatus = Tournament['status']

export const TOURNAMENT_STATUS_LABELS: Record<TournamentStatus, string> = {
  upcoming: 'Скоро',
  ongoing: 'Идёт',
  finished: 'Завершён',
}

const TOURNAMENT_STATUS_TONES: Record<TournamentStatus, BadgeTone> = {
  upcoming: 'scheduled',
  ongoing: 'live',
  finished: 'finished',
}

export function TournamentStatusBadge({ status }: { status: TournamentStatus }) {
  return <StatusBadge tone={TOURNAMENT_STATUS_TONES[status]}>{TOURNAMENT_STATUS_LABELS[status]}</StatusBadge>
}
