// Туры в моках: список, правка администратором и закрытие с начислением фэнтези-очков.

import type { Round, RoundInput } from '../types'
import { conflict, db, findRound, findTournament, invalid, nextId, type RoundRow } from './db'
import { awareDateTime, rejectNulls } from './admin'
import { awardRoundPoints } from './fantasy'

export function toRound(round: RoundRow): Round {
  return { ...round }
}

export function tournamentRounds(tournamentId: number): Round[] {
  findTournament(tournamentId)
  return db.rounds
    .filter((r) => r.tournament_id === tournamentId)
    .sort((a, b) => a.number - b.number)
    .map(toRound)
}

// Тексты ошибок — как в backend/app/routers/rounds.py и schemas/admin.py.
const CLOSED_ROUND_ERROR = 'Тур уже закрыт, очки по нему начислены. Менять его нельзя.'
const ROUND_FIELDS = ['number', 'title', 'deadline']

function validateRound(tournamentId: number, input: Partial<RoundInput>, selfId: number | null): RoundInput {
  const number = input.number
  if (typeof number !== 'number' || !Number.isInteger(number) || number < 1 || number > 999) {
    invalid('Номер тура — целое число от 1 до 999')
  }
  if (typeof input.title !== 'string' || !input.title.trim()) invalid('Укажите название тура')
  if (input.title.trim().length > 50) invalid('Название тура — до 50 символов')
  const deadline = awareDateTime(input.deadline, 'Укажите дедлайн с часовым поясом')
  const sameNumber = db.rounds.find((r) => r.tournament_id === tournamentId && r.number === number && r.id !== selfId)
  if (sameNumber) conflict(`Тур с номером ${number} в турнире уже есть`)
  return { number, title: input.title.trim(), deadline }
}

export function createRound(tournamentId: number, body: unknown): Round {
  findTournament(tournamentId)
  const fields = validateRound(tournamentId, (body ?? {}) as Partial<RoundInput>, null)
  const round: RoundRow = { id: nextId(db.rounds), tournament_id: tournamentId, closed_at: null, ...fields }
  db.rounds.push(round)
  return toRound(round)
}

export function updateRound(roundId: number, body: unknown): Round {
  const round = findRound(roundId)
  if (round.closed_at !== null) conflict(CLOSED_ROUND_ERROR)
  rejectNulls(body, ROUND_FIELDS)
  Object.assign(round, validateRound(round.tournament_id, { ...round, ...(body as Partial<RoundInput>) }, round.id))
  return toRound(round)
}

// Матчи тура остаются в календаре, просто без тура (на бэкенде — ondelete SET NULL).
export function deleteRound(roundId: number): void {
  const round = findRound(roundId)
  if (round.closed_at !== null) conflict(CLOSED_ROUND_ERROR)
  db.matches.forEach((match) => {
    if (match.round_id === round.id) match.round_id = null
  })
  db.rounds.splice(db.rounds.indexOf(round), 1)
  db.lineups = db.lineups.filter((l) => l.round_id !== round.id)
}

// Повторное закрытие ничего не пересчитывает и отдаёт тот же тур.
export function closeRound(roundId: number, closedAt = new Date().toISOString()): Round {
  const round = findRound(roundId)
  if (round.closed_at !== null) return toRound(round)
  // Тексты — как в backend/app/services/fantasy/close_round.py и scoring.can_close_round.
  const roundMatches = db.matches.filter((m) => m.round_id === round.id).sort((a, b) => a.id - b.id)
  if (roundMatches.length === 0) conflict('В туре нет ни одного матча, закрывать нечего.')
  const problems = roundMatches
    .filter((m) => m.status !== 'finished' && m.status !== 'cancelled')
    .map((m) => `Матч ${m.id} ещё не завершён и не отменён (статус: ${m.status}).`)
  if (problems.length > 0) conflict(['Тур пока нельзя закрыть.', ...problems].join(' '))
  awardRoundPoints(round)
  round.closed_at = closedAt
  return toRound(round)
}
