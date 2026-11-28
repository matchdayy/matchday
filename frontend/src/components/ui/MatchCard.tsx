import type { MatchShort } from '../../api/types'
import { TeamName } from '../TeamName'
import { Card } from './Card'
import { formatMatchDate, formatMatchDay, formatMatchTime } from './format'
import { MatchStatusBadge } from './StatusBadge'

type Props = {
  match: MatchShort
  // false — карточка не ведёт на страницу матча (например, на самой странице матча)
  link?: boolean
}

// Карточка матча из UI-kit: метка статуса, когда и где, команды и крупно счёт.
// У идущего матча и на перерыве — оранжевая полоса слева.
export function MatchCard({ match, link = true }: Props) {
  const inProgress = match.status === 'live' || match.status === 'paused'

  return (
    <Card to={link ? `/matches/${match.id}` : undefined} accent={inProgress ? 'live' : undefined} className="match-card">
      <div className="match-card__meta">
        <MatchStatusBadge status={match.status} />
        <span>
          {/* У запланированного время начала уже стоит крупно вместо счёта — здесь только день */}
          {match.status === 'scheduled' ? formatMatchDay(match.starts_at) : formatMatchDate(match.starts_at)}
          {match.venue && ` · ${match.venue}`}
        </span>
      </div>
      <div className="match-card__teams">
        <span className="match-card__team match-card__team--home">
          <TeamName team={match.home_team} />
        </span>
        <MatchCentre match={match} />
        <span className="match-card__team">
          <TeamName team={match.away_team} />
        </span>
      </div>
    </Card>
  )
}

// Посередине — счёт от сервера; пока его нет, время начала, у отменённого — прочерк.
function MatchCentre({ match }: { match: MatchShort }) {
  if (match.score) {
    const { home, away } = match.score
    return (
      <span className="match-card__score" aria-label={`Счёт ${home}:${away}`}>
        {home}:{away}
      </span>
    )
  }
  if (match.status === 'cancelled') {
    return <span className="match-card__score match-card__score--time">—</span>
  }
  return (
    <span className="match-card__score match-card__score--time" aria-label={`Начало в ${formatMatchTime(match.starts_at)}`}>
      {formatMatchTime(match.starts_at)}
    </span>
  )
}
