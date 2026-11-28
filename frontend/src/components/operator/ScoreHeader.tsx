import type { Match } from '../../api/types'
import { MatchStatusBadge, cx } from '../ui'
import type { GameClock } from './useGameClock'

type Props = {
  match: Match
  clock: GameClock | null
}

// Шапка экрана: команды, счёт, статус и игровое время. Счёт — из ответа сервера.
export function ScoreHeader({ match, clock }: Props) {
  const score = match.score ? `${match.score.home}:${match.score.away}` : '–:–'

  return (
    <header className={cx('op-header', match.status === 'live' && 'op-header--live')}>
      <div className="op-header__top">
        <MatchStatusBadge status={match.status} />
        <span className="op-header__clock" aria-label="Игровое время">
          {clock ? clock.text : '00:00'}
          {clock && <span className="op-header__clock-note">{clock.minute}′</span>}
        </span>
      </div>
      <div className="op-header__score">
        <span className="op-header__team">{match.home_team.name}</span>
        <span className="op-header__goals" aria-label={`Счёт ${score}`}>
          {score}
        </span>
        <span className="op-header__team op-header__team--away">{match.away_team.name}</span>
      </div>
      <p className="op-header__meta">
        {match.tournament.name}
        {match.round && ` · ${match.round.title}`}
        {match.venue && ` · ${match.venue}`}
      </p>
    </header>
  )
}
