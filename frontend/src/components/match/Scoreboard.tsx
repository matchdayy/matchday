import type { Match } from '../../api/types'
import { TeamName } from '../TeamName'
import { Card, formatMatchDate, formatMatchDay, formatMatchTime, MatchStatusBadge } from '../ui'
import { useLiveMinute } from './useLiveMinute'
import './match.css'

type Props = {
  match: Match
  // Когда пришёл ответ сервера — от этого момента досчитываем игровое время
  receivedAt: number
}

// Табло матча: статус, игровое время, команды и крупно счёт.
// У идущего матча и на перерыве — оранжевая полоса слева, как у карточки матча.
export function Scoreboard({ match, receivedAt }: Props) {
  const inProgress = match.status === 'live' || match.status === 'paused'

  return (
    <Card accent={inProgress ? 'live' : undefined} className="scoreboard">
      <div className="scoreboard__status">
        <MatchStatusBadge status={match.status} />
        <ClockLabel match={match} receivedAt={receivedAt} />
      </div>
      <h1 className="scoreboard__teams">
        <span className="scoreboard__team scoreboard__team--home">
          <TeamName team={match.home_team} link />
        </span>
        <ScoreCentre match={match} />
        <span className="scoreboard__team">
          <TeamName team={match.away_team} link />
        </span>
      </h1>
      <p className="scoreboard__meta">
        {/* У запланированного время начала уже стоит крупно вместо счёта — здесь только день */}
        {match.status === 'scheduled' ? formatMatchDay(match.starts_at) : formatMatchDate(match.starts_at)}
        {match.venue && ` · ${match.venue}`}
      </p>
    </Card>
  )
}

// Идёт — минута тикает оранжевым; перерыв — минута, на которой остановились.
function ClockLabel({ match, receivedAt }: Props) {
  const minute = useLiveMinute(match.clock, receivedAt)
  if (minute === null || match.status === 'finished') return null

  if (match.status === 'paused') {
    return <span className="scoreboard__clock">остановились на {minute}′</span>
  }
  return (
    <span className="scoreboard__clock scoreboard__clock--running" aria-label={`Идёт ${minute}-я минута`}>
      {minute}′
    </span>
  )
}

// Счёт присылает сервер; до начала вместо него время начала, у отменённого — прочерк.
function ScoreCentre({ match }: { match: Match }) {
  if (match.score) {
    const { home, away } = match.score
    return (
      <span className="scoreboard__score" aria-label={`Счёт ${home}:${away}`}>
        {home}:{away}
      </span>
    )
  }
  if (match.status === 'cancelled') {
    return <span className="scoreboard__score scoreboard__score--muted">—</span>
  }
  return (
    <span className="scoreboard__score scoreboard__score--muted" aria-label={`Начало в ${formatMatchTime(match.starts_at)}`}>
      {formatMatchTime(match.starts_at)}
    </span>
  )
}
