// Администрирование турнира (#57): данные турнира, туры и календарь,
// ниже — блок команд и игроков (#58). Закрыта RequireRole admin в App.tsx.

import { Link, useParams } from 'react-router'
import { useTournament } from '../api/hooks'
import { AdminRosters } from '../components/admin-rosters/AdminRosters'
import { CalendarSection } from '../components/admin-tournament/CalendarSection'
import { FantasyTeamsWarning } from '../components/admin-tournament/FantasyTeamsWarning'
import { RoundsSection } from '../components/admin-tournament/RoundsSection'
import { TournamentDetails } from '../components/admin-tournament/TournamentDetails'
import { ErrorState } from '../components/ErrorState'
import { PageHeader } from '../components/PageHeader'
import { Loading } from '../components/ui'

export function AdminTournamentPage() {
  const id = Number(useParams().id)
  const tournament = useTournament(id)

  if (tournament.isPending) return <Loading />
  if (tournament.isError) return <ErrorState error={tournament.error} onRetry={() => tournament.refetch()} />

  return (
    <>
      <PageHeader title={tournament.data.name} subtitle={<Link to="/admin">← Администрирование</Link>} />
      <nav className="admin-nav" aria-label="Разделы турнира">
        <a href="#rosters">Команды и игроки</a>
        <Link to="/admin/users">Пользователи</Link>
        <Link to={`/tournaments/${id}`}>Как видят зрители</Link>
      </nav>
      <TournamentDetails tournament={tournament.data} />
      <FantasyTeamsWarning tournamentId={id} />
      <RoundsSection tournamentId={id} />
      <CalendarSection tournamentId={id} />
      <AdminRosters tournamentId={id} />
    </>
  )
}
