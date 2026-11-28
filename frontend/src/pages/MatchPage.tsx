// Экран матча (#41): табло со счётом и игровым временем, лента событий, составы
// и голосование за лучшего игрока (#56). Пока матч идёт или на перерыве, useMatch
// сам опрашивает сервер раз в 3 секунды; у завершённого матча опрос останавливается.

import { Link, useParams } from 'react-router'
import { useMatch } from '../api/hooks'
import { ErrorState } from '../components/ErrorState'
import { EventFeed } from '../components/match/EventFeed'
import { Lineups } from '../components/match/Lineups'
import { Scoreboard } from '../components/match/Scoreboard'
import { Loading } from '../components/ui'
import { MatchVotes } from '../components/votes/MatchVotes'

export function MatchPage() {
  const id = Number(useParams().id)
  const match = useMatch(id)

  if (match.isPending) return <Loading />
  // Ошибку во весь экран — только если данных ещё нет. Если упал очередной опрос,
  // оставляем на экране последний счёт и пишем, что связи нет: опрос продолжится сам.
  const data = match.data
  if (!data) return <ErrorState error={match.error} title="Не удалось загрузить матч" onRetry={() => match.refetch()} />

  return (
    <>
      <p className="match-page__crumbs">
        <Link to={`/tournaments/${data.tournament.id}`}>{data.tournament.name}</Link>
        {data.round && ` · ${data.round.title}`}
      </p>

      <Scoreboard match={data} receivedAt={match.dataUpdatedAt} />
      {match.isRefetchError && (
        <p className="match-page__stale" role="status">
          Нет связи с сервером — на экране последние полученные данные. Пробуем обновить снова.
        </p>
      )}

      <section className="section">
        <h2>Лента событий</h2>
        <EventFeed match={data} />
      </section>

      {/* Голосование выше составов: на телефоне составы длинные, и до блока пришлось бы долго листать */}
      {data.status === 'finished' && <MatchVotes matchId={data.id} />}

      <section className="section">
        <h2>Составы</h2>
        <Lineups match={data} />
      </section>
    </>
  )
}
