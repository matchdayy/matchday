import { useFantasyRules, useTournamentTeams } from '../../api/hooks'
import { plural } from '../ui'

const TEAMS: [string, string, string] = ['команда', 'команды', 'команд']

// В фэнтези-составе squad_size игроков, из одной команды не больше max_per_team.
// Если команд меньше, чем squad_size / max_per_team (с округлением вверх), состав
// по правилам не собрать — предупреждаем администратора заранее, а не зрителя при сохранении.
export function FantasyTeamsWarning({ tournamentId }: { tournamentId: number }) {
  const rules = useFantasyRules()
  const teams = useTournamentTeams(tournamentId)

  if (!rules.data || !teams.data) return null
  const { squad_size, max_per_team } = rules.data
  const needed = Math.ceil(squad_size / max_per_team)
  const count = teams.data.length
  if (count >= needed) return null

  return (
    <p className="admin-warning" role="note">
      Для фэнтези-состава нужно хотя бы {needed} {plural(needed, TEAMS)}: в составе {squad_size}{' '}
      {plural(squad_size, ['игрок', 'игрока', 'игроков'])}, из одной команды — не больше {max_per_team}. Сейчас в
      турнире {count} {plural(count, TEAMS)}.
    </p>
  )
}
