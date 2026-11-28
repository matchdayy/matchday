// Администрирование в моках: турниры, календарь, команды, игроки.
// Удаление того, на что уже ссылаются события или матчи, запрещено (409) — как на бэкенде.

import type {
  Match,
  MatchInput,
  Player,
  PlayerCreate,
  PlayerUpdate,
  Team,
  TeamCreate,
  TeamUpdate,
  Tournament,
  TournamentInput,
} from '../types'
import {
  conflict,
  db,
  findMatch,
  findPlayer,
  findTeam,
  findTournament,
  invalid,
  nextId,
  type MatchRow,
  type PlayerRow,
  type TeamRow,
  type TournamentRow,
} from './db'
import { toMatch, toPlayer, toTeam, toTournament } from './views'

const DATE_RE = /^\d{4}-\d{2}-\d{2}$/
// Время с часовым поясом: "2026-12-01T15:00:00Z" или "...+03:00". Без пояса бэкенд отвечает 422.
const AWARE_DATETIME_RE = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:?\d{2})$/

function nonEmpty(value: unknown, detail: string): string {
  if (typeof value !== 'string' || !value.trim()) invalid(detail)
  return value.trim()
}

function optionalText(value: unknown, detail: string): string | null {
  if (value === null || value === undefined || value === '') return null
  if (typeof value !== 'string') invalid(detail)
  return value.trim()
}

function textUpTo(value: string, max: number, detail: string): string {
  if (value.length > max) invalid(detail)
  return value
}

export function awareDateTime(value: unknown, detail: string): string {
  if (typeof value !== 'string' || !AWARE_DATETIME_RE.test(value) || Number.isNaN(Date.parse(value))) invalid(detail)
  return value
}

// Как _StrictPatch в backend/app/schemas/admin.py: в PATCH null можно прислать
// только в поля, которые и в базе бывают пустыми.
export function rejectNulls(body: unknown, fields: string[], nullable: string[] = []): void {
  if (typeof body !== 'object' || body === null) return
  const values = body as Record<string, unknown>
  const nulls = fields.filter((key) => key in values && values[key] === null && !nullable.includes(key))
  if (nulls.length > 0) invalid(`Поле не может быть пустым: ${nulls.sort().join(', ')}`)
}

// ---------- Турниры ----------
// Тексты ошибок — как в backend/app/routers/admin_tournaments.py и schemas/admin.py.

const TOURNAMENT_FIELDS = ['name', 'sport', 'start_date', 'end_date']

function validateTournament(input: Partial<TournamentInput>): TournamentInput {
  const name = textUpTo(nonEmpty(input.name, 'Укажите название турнира'), 200, 'Название турнира — до 200 символов')
  const sport = textUpTo(nonEmpty(input.sport, 'Укажите вид спорта'), 50, 'Вид спорта — до 50 символов')
  if (typeof input.start_date !== 'string' || !DATE_RE.test(input.start_date)) invalid('Дата начала — в виде 2026-11-01')
  if (typeof input.end_date !== 'string' || !DATE_RE.test(input.end_date)) invalid('Дата окончания — в виде 2026-11-30')
  if (input.end_date < input.start_date) invalid('Турнир не может закончиться раньше, чем начался')
  return { name, sport, start_date: input.start_date, end_date: input.end_date }
}

export function createTournament(body: unknown): Tournament {
  const row: TournamentRow = { id: nextId(db.tournaments), ...validateTournament((body ?? {}) as Partial<TournamentInput>) }
  db.tournaments.push(row)
  return toTournament(row)
}

export function updateTournament(id: number, body: unknown): Tournament {
  const row = findTournament(id)
  rejectNulls(body, TOURNAMENT_FIELDS)
  Object.assign(row, validateTournament({ ...row, ...(body as Partial<TournamentInput>) }))
  return toTournament(row)
}

// На бэкенде команды, игроки, матчи, туры и фэнтези удаляются каскадом в базе.
// Нельзя удалить только турнир, в матчах которого уже есть события: это сыгранная история.
export function deleteTournament(id: number): void {
  const row = findTournament(id)
  const matchIds = new Set(db.matches.filter((m) => m.tournament_id === id).map((m) => m.id))
  if (db.events.some((e) => matchIds.has(e.match_id))) conflict('В матчах турнира уже есть события, удалить его нельзя')
  const teamIds = new Set(db.teams.filter((t) => t.tournament_id === id).map((t) => t.id))
  const fantasyTeamIds = new Set(db.fantasyTeams.filter((t) => t.tournament_id === id).map((t) => t.id))
  const roundIds = new Set(db.rounds.filter((r) => r.tournament_id === id).map((r) => r.id))
  db.matches = db.matches.filter((m) => !matchIds.has(m.id))
  db.statusLog = db.statusLog.filter((e) => !matchIds.has(e.match_id))
  db.votes = db.votes.filter((v) => !matchIds.has(v.match_id))
  db.players = db.players.filter((p) => !teamIds.has(p.team_id))
  db.teams = db.teams.filter((t) => !teamIds.has(t.id))
  db.pointsEntries = db.pointsEntries.filter((p) => !roundIds.has(p.round_id) && !fantasyTeamIds.has(p.fantasy_team_id))
  db.rounds = db.rounds.filter((r) => !roundIds.has(r.id))
  db.fantasyTeams = db.fantasyTeams.filter((t) => !fantasyTeamIds.has(t.id))
  db.lineups = db.lineups.filter((l) => !fantasyTeamIds.has(l.fantasy_team_id))
  db.leagues = db.leagues.filter((l) => l.tournament_id !== id)
  db.tournaments.splice(db.tournaments.indexOf(row), 1)
}

// ---------- Календарь ----------
// Тексты ошибок — как в backend/app/routers/admin_matches.py.

const MATCH_FIELDS = ['home_team_id', 'away_team_id', 'starts_at', 'venue', 'round_id']

function teamOfTournament(teamId: unknown, tournamentId: number) {
  if (typeof teamId !== 'number') invalid('Укажите обе команды')
  const team = db.teams.find((t) => t.id === teamId)
  if (!team || team.tournament_id !== tournamentId) invalid(`Команда с id ${teamId} не играет в этом турнире`)
  return team
}

// Закрытый тур проверяется только при создании и при смене тура: матч, который уже
// стоит в закрытом туре, можно перенести по времени или месту.
function checkRound(tournamentId: number, roundId: number | null): void {
  if (roundId === null) return
  const round = db.rounds.find((r) => r.id === roundId)
  if (!round || round.tournament_id !== tournamentId) invalid(`Тур с id ${roundId} не из этого турнира`)
  if (round.closed_at !== null) conflict('Тур уже закрыт, матчи в него не добавляются')
}

function validateMatch(tournamentId: number, input: Partial<MatchInput>): MatchInput {
  if (input.home_team_id === input.away_team_id) invalid('Команда не может играть сама с собой')
  const home = teamOfTournament(input.home_team_id, tournamentId)
  const away = teamOfTournament(input.away_team_id, tournamentId)
  const venue = optionalText(input.venue, 'Место — строкой')
  return {
    home_team_id: home.id,
    away_team_id: away.id,
    starts_at: awareDateTime(input.starts_at, 'Укажите дату и время с часовым поясом'),
    venue: venue === null ? null : textUpTo(venue, 200, 'Место — до 200 символов'),
    round_id: input.round_id ?? null,
  }
}

export function createMatch(tournamentId: number, body: unknown): Match {
  findTournament(tournamentId)
  const fields = validateMatch(tournamentId, (body ?? {}) as Partial<MatchInput>)
  checkRound(tournamentId, fields.round_id)
  const row: MatchRow = { id: nextId(db.matches), tournament_id: tournamentId, status: 'scheduled', ...fields }
  db.matches.push(row)
  return toMatch(row)
}

function hasEvents(matchId: number): boolean {
  return db.events.some((e) => e.match_id === matchId)
}

export function updateMatch(id: number, body: unknown): Match {
  const row = findMatch(id)
  rejectNulls(body, MATCH_FIELDS, ['venue', 'round_id'])
  const fields = validateMatch(row.tournament_id, { ...row, ...(body as Partial<MatchInput>) })
  const teamsChanged = fields.home_team_id !== row.home_team_id || fields.away_team_id !== row.away_team_id
  if (teamsChanged && hasEvents(id)) {
    conflict(
      'В матче уже есть события, команды поменять нельзя. Если матч начали по ошибке, сначала удалите его события на экране оператора.',
    )
  }
  if (fields.round_id !== row.round_id) checkRound(row.tournament_id, fields.round_id)
  Object.assign(row, fields)
  return toMatch(row)
}

export function deleteMatch(id: number): void {
  const row = findMatch(id)
  if (hasEvents(id)) {
    conflict(
      'В матче уже есть события, удалить его нельзя. Если матч начали по ошибке, удалите его события на экране оператора — после этого матч можно удалить.',
    )
  }
  db.matches.splice(db.matches.indexOf(row), 1)
  db.statusLog = db.statusLog.filter((e) => e.match_id !== id)
  db.votes = db.votes.filter((v) => v.match_id !== id)
}

// ---------- Команды и игроки ----------
// Тексты ошибок и ограничения — как в backend/app/routers/teams.py, players.py и схемах к ним.

const TEAM_NAME_TAKEN = 'Команда с таким названием в турнире уже есть'
const NUMBER_TAKEN = 'Этот номер в команде уже занят'
const PLAYER_IN_USE = 'У игрока есть события в матчах или фэнтези-очки, удалить его нельзя'
const DEFAULT_PRICE = 5

function removeFromLineups(playerIds: Set<number>): void {
  db.lineups.forEach((lineup) => {
    lineup.player_ids = lineup.player_ids.filter((id) => !playerIds.has(id))
  })
}

function teamName(value: unknown, tournamentId: number, selfId: number | null): string {
  const name = textUpTo(nonEmpty(value, 'Укажите название команды'), 100, 'Название команды — до 100 символов')
  const sameName = db.teams.find((t) => t.tournament_id === tournamentId && t.name === name && t.id !== selfId)
  if (sameName) conflict(TEAM_NAME_TAKEN)
  return name
}

export function createTeam(body: unknown): Team {
  const input = (body ?? {}) as Partial<TeamCreate>
  if (typeof input.tournament_id !== 'number') invalid('Укажите турнир')
  const tournament = findTournament(input.tournament_id)
  const team: TeamRow = {
    id: nextId(db.teams),
    tournament_id: tournament.id,
    name: teamName(input.name, tournament.id, null),
    logo_url: optionalText(input.logo_url, 'Логотип — ссылкой'),
  }
  db.teams.push(team)
  return toTeam(team)
}

export function updateTeam(id: number, body: unknown): Team {
  const team = findTeam(id)
  const input = { ...team, ...(body as TeamUpdate) }
  team.name = teamName(input.name, team.tournament_id, team.id)
  team.logo_url = optionalText(input.logo_url, 'Логотип — ссылкой')
  return toTeam(team)
}

export function deleteTeam(id: number): void {
  const team = findTeam(id)
  if (db.matches.some((m) => m.home_team_id === id || m.away_team_id === id)) {
    conflict('У команды есть матчи, сначала удалите их')
  }
  const playerIds = new Set(db.players.filter((p) => p.team_id === id).map((p) => p.id))
  db.players = db.players.filter((p) => !playerIds.has(p.id))
  removeFromLineups(playerIds)
  db.teams.splice(db.teams.indexOf(team), 1)
}

type PlayerFields = Pick<PlayerRow, 'full_name' | 'number' | 'position' | 'photo_url' | 'price'>

// Игроков без номера в команде может быть сколько угодно, с номером — по одному на номер.
function validatePlayer(teamId: number, input: Partial<PlayerFields>, selfId: number | null): PlayerFields {
  const fullName = textUpTo(nonEmpty(input.full_name, 'Укажите имя игрока'), 150, 'Имя игрока — до 150 символов')
  const number = input.number ?? null
  if (number !== null && (!Number.isInteger(number) || number < 0 || number > 99)) invalid('Номер — от 0 до 99')
  if (number !== null && db.players.some((p) => p.team_id === teamId && p.number === number && p.id !== selfId)) {
    conflict(NUMBER_TAKEN)
  }
  if (!Number.isInteger(input.price) || input.price! < 1 || input.price! > 20) invalid('Цена — целое число от 1 до 20')
  const position = optionalText(input.position, 'Позиция — строкой')
  return {
    full_name: fullName,
    number,
    position: position === null ? null : textUpTo(position, 30, 'Позиция — до 30 символов'),
    photo_url: optionalText(input.photo_url, 'Фото — ссылкой'),
    price: input.price!,
  }
}

export function createPlayer(body: unknown): Player {
  const input = (body ?? {}) as Partial<PlayerCreate>
  if (typeof input.team_id !== 'number') invalid('Укажите команду')
  const team = findTeam(input.team_id)
  const player: PlayerRow = {
    id: nextId(db.players),
    team_id: team.id,
    ...validatePlayer(team.id, { ...input, price: input.price ?? DEFAULT_PRICE }, null),
  }
  db.players.push(player)
  return toPlayer(player)
}

export function updatePlayer(id: number, body: unknown): Player {
  const player = findPlayer(id)
  const changes = (body ?? {}) as PlayerUpdate
  // Пропустить имя или цену можно, а стереть — нет: на бэкенде они обязательны.
  if (('full_name' in changes && changes.full_name === null) || ('price' in changes && changes.price === null)) {
    invalid('Поле нельзя очистить')
  }
  Object.assign(player, validatePlayer(player.team_id, { ...player, ...changes }, player.id))
  return toPlayer(player)
}

export function deletePlayer(id: number): void {
  const player = findPlayer(id)
  const hasEvents = db.events.some((e) => e.player_id === id || e.assist_player_id === id)
  if (hasEvents || db.pointsEntries.some((p) => p.player_id === id)) conflict(PLAYER_IN_USE)
  db.players.splice(db.players.indexOf(player), 1)
  removeFromLineups(new Set([id]))
  db.votes = db.votes.filter((v) => v.player_id !== id)
}
