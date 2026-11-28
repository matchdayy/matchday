// Общий рейтинг фэнтези-команд турнира. Открыт всем, входить не нужно;
// блок «Мои лиги» под таблицей — только для вошедших.
// Места и очки считает бэкенд по журналу закрытых туров.

import { Link, useParams } from 'react-router'
import { useFantasyRating, useMe, useTournament } from '../api/hooks'
import { ErrorState } from '../components/ErrorState'
import { PageHeader } from '../components/PageHeader'
import '../components/fantasy-rating/fantasy-rating.css'
import { MyLeagues } from '../components/fantasy-rating/MyLeagues'
import { RatingTable } from '../components/fantasy-rating/RatingTable'
import { Loading } from '../components/ui'

export function FantasyRatingPage() {
  const id = Number(useParams().id)
  const tournament = useTournament(id)
  const rating = useFantasyRating(id)
  const me = useMe()

  return (
    <>
      <PageHeader
        title="Рейтинг фэнтези"
        subtitle={tournament.data && <Link to={`/tournaments/${id}`}>{tournament.data.name}</Link>}
        actions={
          <Link className="button" to={`/tournaments/${id}/fantasy`}>
            Мой состав
          </Link>
        }
      />
      {rating.isPending && <Loading />}
      {rating.isError && <ErrorState error={rating.error} onRetry={() => rating.refetch()} />}
      {rating.data && <RatingTable rows={rating.data} myUserId={me.data?.id ?? null} />}
      {rating.data && rating.data.length > 0 && (
        <p className="text-small text-muted section-note">
          Очки появляются, когда администратор закрывает тур. Нажмите на команду, чтобы увидеть, за что начислены очки.
        </p>
      )}
      <MyLeagues tournamentId={id} />
    </>
  )
}
