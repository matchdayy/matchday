// Запись в моках: экран оператора меняет состояние в памяти, и остальные экраны
// сразу видят новый счёт, таблицу и статистику.
// Проверки повторяют ограничения базы на бэкенде, чтобы ошибки всплывали ещё на моках.

import type { EventType, EventUpdate, Match, MatchEvent, MatchStatus, NewEvent } from '../types'
import { conflict, db, findEvent, findMatch, invalid, type EventRow, type MatchRow, type PlayerRow } from './db'
import { matchClock, toMatch, toMatchEvent } from './views'

const EVENT_TYPES: EventType[] = ['goal', 'yellow_card', 'red_card']
const MIN_MINUTE = 0
const MAX_MINUTE = 150
const REQUIRED_FIELDS = ['type', 'minute', 'player_id', 'is_own_goal'] as const

const ALLOWED_TRANSITIONS: Record<MatchStatus, MatchStatus[]> = {
  scheduled: ['live', 'cancelled'],
  live: ['paused', 'finished'],
  paused: ['live', 'finished'],
  finished: [],
  cancelled: [],
}

// Игрока нет вовсе или он из другой команды — для оператора это одна и та же ошибка,
// поэтому, как и бэкенд, отвечаем 422, а не 404.
function playerOfMatch(playerId: unknown, match: MatchRow, detail: string): PlayerRow {
  const player = typeof playerId === 'number' ? db.players.find((p) => p.id === playerId) : undefined
  if (!player || (player.team_id !== match.home_team_id && player.team_id !== match.away_team_id)) {
    invalid(detail)
  }
  return player
}

type EventFields = Omit<EventRow, 'id' | 'match_id' | 'client_id'>

// Общие проверки для нового и исправленного события — в том же порядке и с теми же
// текстами, что check_event в backend/app/services/match_events.py.
function validateEvent(match: MatchRow, input: Partial<NewEvent>, minute: unknown): EventFields {
  if (!input.type || !EVENT_TYPES.includes(input.type)) invalid('Неизвестный тип события')
  if (typeof minute !== 'number' || !Number.isInteger(minute) || minute < MIN_MINUTE || minute > MAX_MINUTE) {
    invalid(`Минута должна быть от ${MIN_MINUTE} до ${MAX_MINUTE}`)
  }
  const player = playerOfMatch(input.player_id, match, 'Игрок не играет в этом матче')
  const isOwnGoal = input.is_own_goal ?? false
  const assistId = input.assist_player_id ?? null

  if (isOwnGoal && input.type !== 'goal') invalid('Автоголом может быть только гол')
  if (assistId !== null) {
    if (input.type !== 'goal') invalid('У карточки не бывает ассистента')
    if (isOwnGoal) invalid('У автогола не бывает ассистента')
    if (assistId === player.id) invalid('Игрок не может отдать передачу сам себе')
    const assist = db.players.find((p) => p.id === assistId)
    if (!assist || assist.team_id !== player.team_id) invalid('Ассистент должен быть из той же команды, что и забивший')
  }

  return { type: input.type, minute, player_id: player.id, assist_player_id: assistId, is_own_goal: isOwnGoal }
}

export function addEvent(matchId: number, body: unknown): MatchEvent {
  const match = findMatch(matchId)
  const input = (body ?? {}) as Partial<NewEvent>

  // Телефон оператора прислал событие повторно после потери связи — отдаём уже созданное.
  // На бэкенде это ответ 200 вместо 201; fetch-обёртке разница не видна.
  const clientId = input.client_id ?? null
  const duplicate = clientId === null ? undefined : db.events.find((e) => e.client_id === clientId)
  if (duplicate) {
    if (duplicate.match_id !== match.id) conflict('Событие с таким client_id уже записано в другом матче')
    return toMatchEvent(duplicate)
  }

  if (match.status !== 'live' && match.status !== 'paused') {
    conflict('Добавлять события можно только в идущий матч или в матч на паузе')
  }

  // Минуту не прислали — подставляем по игровому времени.
  const minute = input.minute ?? matchClock(match)?.minute ?? MIN_MINUTE
  const row: EventRow = {
    id: db.nextEventId++,
    match_id: match.id,
    client_id: clientId,
    ...validateEvent(match, input, minute),
  }
  db.events.push(row)
  return toMatchEvent(row)
}

export function updateEvent(eventId: number, body: unknown): MatchEvent {
  const event = findEvent(eventId)
  const match = findMatch(event.match_id)
  const patch = (body ?? {}) as EventUpdate
  // Эти поля можно не передавать, но нельзя стереть; передачу стереть можно.
  for (const name of REQUIRED_FIELDS) {
    if (name in patch && patch[name] === null) invalid(`Поле ${name} не может быть пустым`)
  }
  // Поля, которых нет в теле, остаются прежними.
  const merged: Partial<NewEvent> = {
    type: event.type,
    player_id: event.player_id,
    assist_player_id: event.assist_player_id,
    is_own_goal: event.is_own_goal,
    ...patch,
  }
  Object.assign(event, validateEvent(match, merged, patch.minute ?? event.minute))
  return toMatchEvent(event)
}

export function deleteEvent(eventId: number): void {
  const event = findEvent(eventId)
  db.events.splice(db.events.indexOf(event), 1)
}

export function changeStatus(matchId: number, body: unknown): Match {
  const match = findMatch(matchId)
  const status = (body as { status?: MatchStatus } | undefined)?.status
  if (!status || !(status in ALLOWED_TRANSITIONS)) invalid('Неизвестный статус матча')
  if (!ALLOWED_TRANSITIONS[match.status].includes(status)) {
    conflict(`Нельзя перевести матч из ${match.status} в ${status}`)
  }
  match.status = status
  db.statusLog.push({ match_id: match.id, status, at: new Date().toISOString() })
  return toMatch(match)
}
