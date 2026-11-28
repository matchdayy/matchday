// Экран турнира (#40): таблица, матчи, лидеры бомбардиров и ассистентов.
// У каждого блока свои загрузка и ошибка: ошибка таблицы не должна прятать матчи.

import { Link, useParams } from 'react-router'
import { useTournament, useTournamentMatches, useTournamentTable } from '../api/hooks'
import { ErrorState } from '../components/ErrorState'
import { PageHeader } from '../components/PageHeader'
import { Leaders } from '../components/tournament/Leaders'
import { MatchList } from '../components/tournament/MatchList'
import { EmptyState, Loading, StandingsTable, TournamentStatusBadge, formatDateRange, formatSport } from '../components/ui'

export function TournamentPage() {
  const id = Number(useParams().id)
  const tournament = useTournament(id)

  if (tournament.isPending) return <Loading />
  if (tournament.isError) return <ErrorState error={tournament.error} onRetry={() => tournament.refetch()} />

  const { data } = tournament

  return (
    <>
      <PageHeader
        title={data.name}
        subtitle={`${formatSport(data.sport)} · ${formatDateRange(data.start_date, data.end_date)}`}
        actions={<TournamentStatusBadge status={data.status} />}
      />
      <Link className="button" to={`/tournaments/${id}/fantasy/rating`}>
        Фэнтези-лига
      </Link>

      <section className="section">
        <h2>Таблица</h2>
        <TableBlock tournamentId={id} />
      </section>
      <section className="section">
        <h2>Матчи</h2>
        <MatchesBlock tournamentId={id} />
      </section>
      <section className="section">
        <h2>Лидеры</h2>
        <Leaders tournamentId={id} />
      </section>
    </>
  )
}

function TableBlock({ tournamentId }: { tournamentId: number }) {
  const table = useTournamentTable(tournamentId)

  if (table.isPending) return <Loading />
  if (table.isError) return <ErrorState error={table.error} onRetry={() => table.refetch()} />
  if (table.data.length === 0) return <EmptyState>Команд пока нет.</EmptyState>

  // Пока ни одного завершённого матча, сервер отдаёт таблицу с нулями — объясняем почему.
  const nobodyPlayed = table.data.every((row) => row.played === 0)
  return <StandingsTable rows={table.data} note={nobodyPlayed ? 'Матчей ещё не было.' : undefined} />
}

function MatchesBlock({ tournamentId }: { tournamentId: number }) {
  const matches = useTournamentMatches(tournamentId)

  if (matches.isPending) return <Loading />
  if (matches.isError) return <ErrorState error={matches.error} onRetry={() => matches.refetch()} />
  return <MatchList matches={matches.data} />
}
