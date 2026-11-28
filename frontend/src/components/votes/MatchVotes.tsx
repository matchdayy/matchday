// Голосование за лучшего игрока матча (#56). Блок вставлен в MatchPage одной строкой
// и показывается только у завершённого матча. Открыто 24 часа после завершения:
// пока открыто — выбор игрока и «Проголосовать», после своего голоса — результаты,
// после закрытия — победитель. Кто победил и открыто ли голосование, решает сервер.

import { Link, useLocation } from 'react-router'
import { ApiError } from '../../api/client'
import { useMatch, useMatchVotes, useMe, useVote } from '../../api/hooks'
import type { Match, PlayerShort, VoteResults } from '../../api/types'
import { ErrorState } from '../ErrorState'
import { Card, EmptyState, formatMatchDate, Loading } from '../ui'
import { VoteBars } from './VoteBars'
import { VotePicker } from './VotePicker'
import { pluralVotes, teamName } from './voteText'
import './votes.css'

export function MatchVotes({ matchId }: { matchId: number }) {
  const votes = useMatchVotes(matchId)
  // Игроков для выбора берём из уже загруженного матча: тот же ключ кэша, лишнего запроса нет.
  const match = useMatch(matchId)
  const me = useMe()
  const vote = useVote(matchId)

  const submit = (playerId: number) =>
    vote.mutate(playerId, {
      // 409 — уже голосовал (например, в соседней вкладке) или голосование закрылось:
      // перечитываем итоги, чтобы блок показал актуальное состояние.
      onError: (error) => {
        if (error instanceof ApiError && error.status === 409) void votes.refetch()
      },
    })

  return (
    <section className="section votes" aria-labelledby="votes-title">
      <h2 id="votes-title">Лучший игрок матча</h2>
      {votes.isPending || match.isPending || me.isPending ? (
        <Loading />
      ) : votes.isError ? (
        <ErrorState error={votes.error} title="Не удалось загрузить голосование" onRetry={() => votes.refetch()} />
      ) : !match.data ? (
        <ErrorState error={match.error} onRetry={() => match.refetch()} />
      ) : votes.data.is_open ? (
        <OpenVoting
          results={votes.data}
          match={match.data}
          signedIn={me.data !== null}
          pending={vote.isPending}
          onVote={submit}
          onChange={() => vote.reset()}
        />
      ) : (
        <ClosedVoting results={votes.data} match={match.data} />
      )}
      {vote.error && (
        <p className="votes__error" role="alert">
          {vote.error instanceof ApiError ? vote.error.detail : 'Голос не отправлен. Попробуйте ещё раз.'}
        </p>
      )}
    </section>
  )
}

type OpenProps = {
  results: VoteResults
  match: Match
  signedIn: boolean
  pending: boolean
  onVote: (playerId: number) => void
  onChange: () => void
}

function OpenVoting({ results, match, signedIn, pending, onVote, onChange }: OpenProps) {
  const location = useLocation()
  const deadline = results.closes_at && (
    <p className="votes__deadline">Голосовать можно до {formatMatchDate(results.closes_at)}</p>
  )

  if (results.my_vote_player_id !== null) {
    return (
      <div className="stack">
        {deadline}
        <MyVote results={results} match={match} />
        <VoteBars results={results} match={match} />
      </div>
    )
  }

  if (!signedIn) {
    const next = encodeURIComponent(location.pathname + location.search)
    return (
      <div className="stack">
        {deadline}
        <Card className="votes__login">
          <p>Голосовать могут вошедшие пользователи — один голос на матч.</p>
          <Link className="button button--primary" to={`/login?next=${next}`}>
            Войти, чтобы проголосовать
          </Link>
        </Card>
      </div>
    )
  }

  return (
    <div className="stack">
      {deadline}
      <VotePicker match={match} pending={pending} onVote={onVote} onChange={onChange} />
    </div>
  )
}

function ClosedVoting({ results, match }: { results: VoteResults; match: Match }) {
  return (
    <div className="stack">
      <Outcome results={results} match={match} />
      {results.my_vote_player_id !== null && <MyVote results={results} match={match} />}
      {results.results.length > 0 && <VoteBars results={results} match={match} />}
      {results.closes_at && (
        <p className="votes__deadline">Голосование закрылось {formatMatchDate(results.closes_at)}</p>
      )}
    </div>
  )
}

// Победитель крупно; если первое место делят несколько игроков — так и пишем
// и показываем всех, у кого поровну. Сервер объявляет победителя только одного.
function Outcome({ results, match }: { results: VoteResults; match: Match }) {
  const rows = results.results
  if (results.winner) {
    const row = rows.find((r) => r.player.id === results.winner?.id)
    return (
      <Card className="votes-winner">
        <p className="votes-winner__label">Победитель голосования</p>
        <Link className="votes-winner__name" to={`/players/${results.winner.id}`}>
          {results.winner.full_name}
        </Link>
        {row && (
          <p className="votes-winner__meta">
            {teamName(match, row.team_id)} · {row.votes} {pluralVotes(row.votes)}
          </p>
        )}
      </Card>
    )
  }
  if (rows.length === 0) {
    return <EmptyState>Голосование закрыто. Никто не проголосовал.</EmptyState>
  }

  const top = rows[0].votes
  const leaders = rows.filter((r) => r.votes === top)
  return (
    <Card className="votes-winner votes-winner--tie">
      <p className="votes-winner__label">Победитель не определён</p>
      <p>
        Поровну — по {top} {pluralVotes(top)} — у игроков:
      </p>
      <ul className="votes-winner__list">
        {leaders.map((r) => (
          <li key={r.player.id}>
            <Link to={`/players/${r.player.id}`}>{r.player.full_name}</Link>
            <span className="text-muted"> · {teamName(match, r.team_id)}</span>
          </li>
        ))}
      </ul>
    </Card>
  )
}

function MyVote({ results, match }: { results: VoteResults; match: Match }) {
  const player = findPlayer(results, match, results.my_vote_player_id)
  return (
    <p className="votes__mine">
      Ваш голос:{' '}
      {player ? <Link to={`/players/${player.id}`}>{player.full_name}</Link> : 'игрок не найден'}
    </p>
  )
}

function findPlayer(results: VoteResults, match: Match, playerId: number | null): PlayerShort | null {
  if (playerId === null) return null
  return (
    results.results.find((r) => r.player.id === playerId)?.player ??
    [...match.home_players, ...match.away_players].find((p) => p.id === playerId) ??
    null
  )
}
