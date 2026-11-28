// Подписи и мелкие помощники экрана оператора. Счёт здесь не считается —
// его отдаёт сервер в match.score.

import type { EventType, Match, PlayerShort, TeamShort } from '../../api/types'

export const EVENT_LABELS: Record<EventType, string> = {
  goal: 'Гол',
  yellow_card: 'Жёлтая карточка',
  red_card: 'Красная карточка',
}

export const MIN_MINUTE = 0
export const MAX_MINUTE = 150

// Демо-данные и анкеты — «Имя Фамилия»: на кнопке крупно фамилия, имя мельче.
export function splitName(fullName: string): { surname: string; firstName: string } {
  const parts = fullName.trim().split(/\s+/)
  if (parts.length < 2) return { surname: fullName, firstName: '' }
  return { surname: parts[parts.length - 1], firstName: parts.slice(0, -1).join(' ') }
}

export function playerLabel(player: PlayerShort): string {
  return player.number === null ? player.full_name : `№${player.number} ${player.full_name}`
}

export function teamOf(match: Match, teamId: number): TeamShort {
  return match.home_team.id === teamId ? match.home_team : match.away_team
}

export function opponentId(match: Match, teamId: number): number {
  return match.home_team.id === teamId ? match.away_team.id : match.home_team.id
}

export function playersOf(match: Match, teamId: number): PlayerShort[] {
  const players = match.home_team.id === teamId ? match.home_players : match.away_players
  // По номеру: оператор ищет игрока по цифре на футболке
  return [...players].sort((a, b) => (a.number ?? 999) - (b.number ?? 999))
}

export function findPlayer(match: Match, playerId: number): PlayerShort | undefined {
  return [...match.home_players, ...match.away_players].find((p) => p.id === playerId)
}

export function clampMinute(minute: number): number {
  return Math.min(MAX_MINUTE, Math.max(MIN_MINUTE, minute))
}

// Что мастер гола или карточки отдаёт наружу: все поля события, минута запомнена
// в момент ввода — событие из офлайн-очереди может дойти до сервера намного позже.
export type EventInput = {
  type: EventType
  minute: number
  player_id: number
  assist_player_id: number | null
  is_own_goal: boolean
}
