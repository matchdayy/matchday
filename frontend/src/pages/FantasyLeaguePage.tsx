// Рейтинг приватной лиги: та же таблица, что общий рейтинг, только участники лиги.
// Ручки «лига по id» в контракте нет. Турнир узнаём из строк рейтинга (fantasy_team.tournament_id),
// а название и код приглашения — из моих лиг этого турнира. Код видят только участники:
// постороннему лига в «моих» не попадётся, и код не покажется.

import { Link, useParams } from 'react-router'
import { useLeagueRating, useMe, useMyLeagues } from '../api/hooks'
import type { FantasyLeague } from '../api/types'
import { ErrorState } from '../components/ErrorState'
import { PageHeader } from '../components/PageHeader'
import { CopyCode } from '../components/fantasy-rating/CopyCode'
import '../components/fantasy-rating/fantasy-rating.css'
import { RatingTable } from '../components/fantasy-rating/RatingTable'
import { Card, Loading } from '../components/ui'

export function FantasyLeaguePage() {
  const id = Number(useParams().id)
  const rating = useLeagueRating(id)
  const me = useMe()

  if (rating.isPending) return <Loading />
  if (rating.isError) return <ErrorState error={rating.error} onRetry={() => rating.refetch()} />

  const tournamentId = rating.data[0]?.fantasy_team.tournament_id ?? null
  const myUserId = me.data?.id ?? null

  return (
    <>
      {me.data && tournamentId !== null ? (
        <MemberHeader leagueId={id} tournamentId={tournamentId} />
      ) : (
        <>
          <PageHeader title="Рейтинг лиги" />
          <p className="text-muted text-small section-gap">Код приглашения видят только участники лиги.</p>
        </>
      )}
      <RatingTable rows={rating.data} myUserId={myUserId} />
      {tournamentId !== null && (
        <p className="section">
          <Link to={`/tournaments/${tournamentId}/fantasy/rating`}>Общий рейтинг турнира</Link>
        </p>
      )}
    </>
  )
}

// Название лиги и код приглашения — если я в ней состою.
function MemberHeader({ leagueId, tournamentId }: { leagueId: number; tournamentId: number }) {
  const leagues = useMyLeagues(tournamentId)
  const league: FantasyLeague | undefined = leagues.data?.find((l) => l.id === leagueId)

  if (leagues.isPending) return <PageHeader title="Рейтинг лиги" />

  return (
    <>
      <PageHeader title={league?.name ?? 'Рейтинг лиги'} subtitle={league ? 'Рейтинг лиги' : undefined} />
      {leagues.isError && <ErrorState error={leagues.error} onRetry={() => leagues.refetch()} />}
      {league?.invite_code ? (
        <Card className="section-gap">
          <CopyCode code={league.invite_code} />
        </Card>
      ) : (
        !leagues.isError && (
          <p className="text-muted text-small section-gap">Код приглашения видят только участники лиги.</p>
        )
      )}
    </>
  )
}
