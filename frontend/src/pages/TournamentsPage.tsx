// Главная — список турниров (#39).

import { useTournaments } from '../api/hooks'
import type { Tournament } from '../api/types'
import { ErrorState } from '../components/ErrorState'
import { PageHeader } from '../components/PageHeader'
import { TournamentCard } from '../components/tournaments/TournamentCard'
import { EmptyState, Loading } from '../components/ui'

// Сначала идущие, потом предстоящие, потом завершённые.
const STATUS_ORDER: Record<Tournament['status'], number> = { ongoing: 0, upcoming: 1, finished: 2 }

// Внутри группы — ближайшие сверху: предстоящие по возрастанию даты начала,
// завершённые — самые свежие первыми.
function sortTournaments(tournaments: Tournament[]): Tournament[] {
  return [...tournaments].sort((a, b) => {
    const byStatus = STATUS_ORDER[a.status] - STATUS_ORDER[b.status]
    if (byStatus !== 0) return byStatus
    const byDate = a.start_date.localeCompare(b.start_date)
    return a.status === 'finished' ? -byDate : byDate
  })
}

export function TournamentsPage() {
  const tournaments = useTournaments()

  return (
    <>
      <PageHeader title="Турниры" />

      {tournaments.isPending && <Loading />}
      {tournaments.isError && <ErrorState error={tournaments.error} onRetry={() => tournaments.refetch()} />}
      {tournaments.data?.length === 0 && <EmptyState>Турниров пока нет.</EmptyState>}
      {tournaments.data && tournaments.data.length > 0 && (
        <ul className="grid grid--3">
          {sortTournaments(tournaments.data).map((tournament) => (
            <li key={tournament.id}>
              <TournamentCard tournament={tournament} />
            </li>
          ))}
        </ul>
      )}
    </>
  )
}
