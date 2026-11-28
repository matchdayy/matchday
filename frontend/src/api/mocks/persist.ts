// Фэнтези-команды, составы и лиги моков переживают перезагрузку страницы: собрать состав,
// обновить страницу и увидеть его — обычная проверка экрана фэнтези.
// Храним в sessionStorage, а не в localStorage: новая вкладка начинает с исходных демо-данных,
// и сломанное состояние не тянется за разработчиком вечно.
// Остальное (события, статусы матчей, туры, пользователи) по-прежнему сбрасывается.

import { db, type FantasyTeamRow, type LeagueRow, type LineupRow } from './db'

// Номер в ключе: поменялся формат — старые сохранения просто не читаются.
const STORAGE_KEY = 'matchday-mocks-fantasy-v1'

type Snapshot = {
  fantasyTeams: FantasyTeamRow[]
  lineups: LineupRow[]
  leagues: LeagueRow[]
}

export function saveFantasySnapshot(): void {
  const snapshot: Snapshot = { fantasyTeams: db.fantasyTeams, lineups: db.lineups, leagues: db.leagues }
  try {
    sessionStorage.setItem(STORAGE_KEY, JSON.stringify(snapshot))
  } catch {
    // Хранилище недоступно (приватный режим) — после перезагрузки будут исходные данные.
  }
}

function readSnapshot(): Snapshot | null {
  try {
    const raw = sessionStorage.getItem(STORAGE_KEY)
    if (!raw) return null
    const data = JSON.parse(raw) as Partial<Snapshot>
    if (!Array.isArray(data.fantasyTeams) || !Array.isArray(data.lineups) || !Array.isArray(data.leagues)) return null
    return data as Snapshot
  } catch {
    return null
  }
}

// Вызывается после seedDemoData. Команды зарегистрированных в моках пользователей
// выбрасываем: сами пользователи после перезагрузки пропадают, а их id достался бы
// следующему, кто зарегистрируется, — вместе с чужой командой.
export function restoreFantasySnapshot(): void {
  const snapshot = readSnapshot()
  if (!snapshot) return
  const userIds = new Set(db.users.map((u) => u.id))
  const playerIds = new Set(db.players.map((p) => p.id))
  const roundIds = new Set(db.rounds.map((r) => r.id))

  db.fantasyTeams = snapshot.fantasyTeams.filter((t) => userIds.has(t.owner_id))
  const teamIds = new Set(db.fantasyTeams.map((t) => t.id))
  db.lineups = snapshot.lineups.filter(
    (l) => teamIds.has(l.fantasy_team_id) && roundIds.has(l.round_id) && l.player_ids.every((id) => playerIds.has(id)),
  )
  db.leagues = snapshot.leagues.map((league) => ({
    ...league,
    member_team_ids: league.member_team_ids.filter((id) => teamIds.has(id)),
  }))
  // Журнал очков закрытого тура не сохраняем — он строится заново при загрузке.
  // Записи удалённых команд в нём не нужны.
  db.pointsEntries = db.pointsEntries.filter((p) => teamIds.has(p.fantasy_team_id))
}
