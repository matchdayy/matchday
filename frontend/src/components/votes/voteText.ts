import type { Match } from '../../api/types'

// «1 голос», «2 голоса», «5 голосов», «11 голосов», «21 голос».
export function pluralVotes(count: number): string {
  const mod10 = count % 10
  const mod100 = count % 100
  if (mod10 === 1 && mod100 !== 11) return 'голос'
  if (mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14)) return 'голоса'
  return 'голосов'
}

// В итогах у игрока только team_id — название берём из матча.
export function teamName(match: Match, teamId: number): string {
  if (teamId === match.home_team.id) return match.home_team.name
  if (teamId === match.away_team.id) return match.away_team.name
  return ''
}
