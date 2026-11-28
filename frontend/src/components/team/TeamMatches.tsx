import { useTournamentMatches } from '../../api/hooks'
import { ErrorState } from '../ErrorState'
import { EmptyState, Loading, MatchCard } from '../ui'

type Props = { tournamentId: number; teamId: number }

// Отдельной ручки «матчи команды» в контракте нет — берём матчи турнира
// и оставляем те, где команда играет дома или в гостях.
export function TeamMatches({ tournamentId, teamId }: Props) {
  const matches = useTournamentMatches(tournamentId)

  if (matches.isPending) return <Loading />
  if (matches.isError) return <ErrorState error={matches.error} onRetry={() => matches.refetch()} />

  const teamMatches = matches.data.filter((m) => m.home_team.id === teamId || m.away_team.id === teamId)
  if (teamMatches.length === 0) return <EmptyState>Матчей пока нет.</EmptyState>

  return (
    <ul className="grid grid--2">
      {teamMatches.map((match) => (
        <li key={match.id}>
          <MatchCard match={match} />
        </li>
      ))}
    </ul>
  )
}
