// Журнал начислений фэнтези-очков с привязкой к событию: за какой тур, какой игрок,
// за что, на какой минуте и в каком матче. Открыт всем.
// Ручки «фэнтези-команда по id» в контракте нет. Турнир узнаём по матчу из первой записи журнала,
// а дальше берём туры, матчи и рейтинг турнира — из рейтинга же название команды и владелец.
// Очки начисляет бэкенд при закрытии тура, итог тура — сумма показанных строк.

import { useState } from 'react'
import { Link, useParams } from 'react-router'
import { useFantasyPoints, useFantasyRating, useMatch, useRounds, useTournamentMatches } from '../api/hooks'
import type { RatingRow, Round } from '../api/types'
import { ErrorState } from '../components/ErrorState'
import { PageHeader } from '../components/PageHeader'
import '../components/fantasy-rating/fantasy-rating.css'
import { PointsJournal } from '../components/fantasy-rating/PointsJournal'
import '../components/fantasy-squad/fantasy-squad.css'
import { RoundTabs } from '../components/fantasy-squad/RoundTabs'
import { EmptyState, Loading } from '../components/ui'

export function FantasyPointsPage() {
  const teamId = Number(useParams().id)
  const all = useFantasyPoints(teamId)

  if (all.isPending) return <Loading />
  if (all.isError) return <ErrorState error={all.error} onRetry={() => all.refetch()} />
  if (all.data.length === 0) {
    return (
      <>
        <PageHeader title="Журнал очков" />
        <EmptyState>Очков пока нет: они начисляются, когда администратор закрывает тур.</EmptyState>
      </>
    )
  }
  return <WithTournament teamId={teamId} matchId={all.data[0].match_id} />
}

function WithTournament({ teamId, matchId }: { teamId: number; matchId: number }) {
  const match = useMatch(matchId)

  if (match.isPending) return <Loading />
  if (match.isError) return <ErrorState error={match.error} onRetry={() => match.refetch()} />
  return <Journal teamId={teamId} tournamentId={match.data.tournament.id} />
}

function Journal({ teamId, tournamentId }: { teamId: number; tournamentId: number }) {
  const rounds = useRounds(tournamentId)
  const rating = useFantasyRating(tournamentId)
  const [selectedId, setSelectedId] = useState<number | null>(null)

  const failed = [rounds, rating].find((query) => query.isError)
  if (failed) return <ErrorState error={failed.error} onRetry={() => failed.refetch()} />
  if (!rounds.data || !rating.data) return <Loading />

  const row = rating.data.find((r) => r.fantasy_team.id === teamId)
  // Очки есть только у закрытых туров — незакрытые в переключателе видны, но неактивны.
  const allRounds = [...rounds.data].sort((a, b) => a.number - b.number)
  const closed = allRounds.filter((r) => r.closed_at !== null)
  const lastClosed = closed[closed.length - 1]
  const round = closed.find((r) => r.id === selectedId) ?? lastClosed

  return (
    <>
      <PageHeader
        title={row ? row.fantasy_team.name : 'Журнал очков'}
        subtitle={row ? <TeamSubtitle row={row} /> : undefined}
        actions={
          <Link className="button" to={`/tournaments/${tournamentId}/fantasy/rating`}>
            Рейтинг
          </Link>
        }
      />
      {!round ? (
        <EmptyState>Закрытых туров пока нет — очки начисляются при закрытии тура.</EmptyState>
      ) : (
        <>
          {allRounds.length > 1 && (
            <RoundTabs
              label="Тур"
              rounds={allRounds}
              selectedId={round.id}
              onSelect={setSelectedId}
              isDisabled={(r) => r.closed_at === null}
              note={(r) => (r.closed_at === null ? 'ещё не закрыт' : 'закрыт')}
            />
          )}
          <RoundJournal
            key={round.id}
            teamId={teamId}
            tournamentId={tournamentId}
            round={round}
            ratingRow={round.id === lastClosed?.id ? row : undefined}
          />
        </>
      )}
    </>
  )
}

function TeamSubtitle({ row }: { row: RatingRow }) {
  return (
    <>
      {row.fantasy_team.owner.display_name} · {row.position}-е место · всего {row.points}
    </>
  )
}

type RoundJournalProps = {
  teamId: number
  tournamentId: number
  round: Round
  // Строка рейтинга — только для последнего закрытого тура, у него в рейтинге есть «очки за тур»
  ratingRow?: RatingRow
}

function RoundJournal({ teamId, tournamentId, round, ratingRow }: RoundJournalProps) {
  const entries = useFantasyPoints(teamId, round.id)
  const matches = useTournamentMatches(tournamentId)

  if (entries.isPending) return <Loading />
  if (entries.isError) return <ErrorState error={entries.error} onRetry={() => entries.refetch()} />

  return (
    <section aria-label={`Очки за ${round.title}`}>
      <PointsJournal entries={entries.data} matches={matches.data ?? []} />
      {ratingRow && (
        <p className="text-small text-muted section-note">
          В рейтинге за {round.title.toLowerCase()}: {ratingRow.last_round_points}.
        </p>
      )}
    </section>
  )
}
