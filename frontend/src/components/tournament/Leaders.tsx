import { useTournamentAssists, useTournamentScorers } from '../../api/hooks'
import { ErrorState } from '../ErrorState'
import { EmptyState, Loading, PlayerCard, plural } from '../ui'

// Сколько лидеров показывать в каждом списке
const LEADERS_LIMIT = 5

// Лидеры турнира: бомбардиры и ассистенты. Цифры считает сервер по событиям матчей.
// У каждого списка свои загрузка и ошибка — сбой одного не прячет другой.
export function Leaders({ tournamentId }: { tournamentId: number }) {
  return (
    <div className="grid grid--2">
      <Scorers tournamentId={tournamentId} />
      <Assists tournamentId={tournamentId} />
    </div>
  )
}

function Scorers({ tournamentId }: { tournamentId: number }) {
  const scorers = useTournamentScorers(tournamentId)

  return (
    <div>
      <h3 className="section__subtitle">Бомбардиры</h3>
      {scorers.isPending && <Loading />}
      {scorers.isError && <ErrorState error={scorers.error} onRetry={() => scorers.refetch()} />}
      {scorers.data?.length === 0 && <EmptyState>Голов пока нет.</EmptyState>}
      {scorers.data && scorers.data.length > 0 && (
        <ol className="list">
          {scorers.data.slice(0, LEADERS_LIMIT).map((row) => (
            <li key={row.player.id}>
              <PlayerCard
                player={row.player}
                team={row.team}
                value={row.goals}
                valueLabel={plural(row.goals, ['гол', 'гола', 'голов'])}
              />
            </li>
          ))}
        </ol>
      )}
    </div>
  )
}

function Assists({ tournamentId }: { tournamentId: number }) {
  const assists = useTournamentAssists(tournamentId)

  return (
    <div>
      <h3 className="section__subtitle">Ассистенты</h3>
      {assists.isPending && <Loading />}
      {assists.isError && <ErrorState error={assists.error} onRetry={() => assists.refetch()} />}
      {assists.data?.length === 0 && <EmptyState>Передач пока нет.</EmptyState>}
      {assists.data && assists.data.length > 0 && (
        <ol className="list">
          {assists.data.slice(0, LEADERS_LIMIT).map((row) => (
            <li key={row.player.id}>
              <PlayerCard
                player={row.player}
                team={row.team}
                value={row.assists}
                valueLabel={plural(row.assists, ['передача', 'передачи', 'передач'])}
              />
            </li>
          ))}
        </ol>
      )}
    </div>
  )
}
