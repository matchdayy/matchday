// Экран команды (#43): турнир, состав и матчи команды.

import { Link, useParams } from 'react-router'
import { useTeam } from '../api/hooks'
import { ErrorState } from '../components/ErrorState'
import { PageHeader } from '../components/PageHeader'
import { TeamName } from '../components/TeamName'
import { TeamMatches } from '../components/team/TeamMatches'
import { EmptyState, Loading, PlayerCard } from '../components/ui'

export function TeamPage() {
  const id = Number(useParams().id)
  const team = useTeam(id)

  if (team.isPending) return <Loading />
  if (team.isError) return <ErrorState error={team.error} onRetry={() => team.refetch()} />

  const { data } = team

  return (
    <>
      <PageHeader
        title={<TeamName team={data} />}
        subtitle={<Link to={`/tournaments/${data.tournament.id}`}>{data.tournament.name}</Link>}
      />

      <section className="section">
        <h2>Состав</h2>
        {data.players.length === 0 ? (
          <EmptyState>Состав пока не заявлен.</EmptyState>
        ) : (
          <ul className="grid grid--2">
            {data.players.map((player) => (
              <li key={player.id}>
                <PlayerCard player={player} />
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="section">
        <h2>Матчи</h2>
        <TeamMatches tournamentId={data.tournament.id} teamId={data.id} />
      </section>
    </>
  )
}
