import { Link } from 'react-router'
import type { EventType, Match, MatchEvent, TeamShort } from '../../api/types'
import { Card, cx, EmptyState, formatMatchDate } from '../ui'
import './match.css'

const EVENT_TITLES: Record<EventType, string> = {
  goal: 'Гол',
  yellow_card: 'Жёлтая карточка',
  red_card: 'Красная карточка',
}

// Лента событий по минутам — в том порядке, в каком её отдаёт сервер.
export function EventFeed({ match }: { match: Match }) {
  if (match.status === 'scheduled') {
    return (
      <EmptyState>
        Матч ещё не начался. Начало — {formatMatchDate(match.starts_at)}.
      </EmptyState>
    )
  }
  if (match.status === 'cancelled') {
    return <EmptyState>Матч отменён.</EmptyState>
  }
  if (match.events.length === 0) {
    return <EmptyState>Событий пока нет.</EmptyState>
  }

  return (
    <Card flush>
      <ol className="event-feed">
        {match.events.map((event) => (
          <EventRow key={event.id} event={event} match={match} />
        ))}
      </ol>
    </Card>
  )
}

function EventRow({ event, match }: { event: MatchEvent; match: Match }) {
  // team_id — команда игрока. Автогол засчитывается сопернику, это пишем отдельно.
  const playerTeam = teamById(match, event.team_id)
  const opponent = playerTeam?.id === match.home_team.id ? match.away_team : match.home_team

  return (
    <li className="event">
      <span className="event__minute">{event.minute}′</span>
      <EventIcon event={event} />
      <div className="event__body">
        <p className="event__title">
          {EVENT_TITLES[event.type]}
          {event.is_own_goal && <span className="event__tag">Автогол</span>}
        </p>
        <p>
          <Link to={`/players/${event.player.id}`}>{event.player.full_name}</Link>
          {playerTeam && <span className="event__team"> · {playerTeam.name}</span>}
        </p>
        {event.is_own_goal && <p className="event__note">Гол засчитан команде {opponent.name}</p>}
        {event.assist && (
          <p className="event__note">
            Передача: <Link to={`/players/${event.assist.id}`}>{event.assist.full_name}</Link>
          </p>
        )}
      </div>
    </li>
  )
}

function teamById(match: Match, teamId: number): TeamShort | null {
  if (teamId === match.home_team.id) return match.home_team
  if (teamId === match.away_team.id) return match.away_team
  return null
}

// Значок события: мяч для гола (у автогола — красный), прямоугольник для карточек.
// Рядом всегда есть текст, поэтому значок скрыт от экранного диктора.
function EventIcon({ event }: { event: MatchEvent }) {
  if (event.type === 'goal') {
    return (
      <svg className={cx('event__icon event__ball', event.is_own_goal && 'event__ball--own')} viewBox="0 0 20 20" aria-hidden="true">
        <circle cx="10" cy="10" r="8.5" fill="none" stroke="currentColor" strokeWidth="1.5" />
        <path d="M10 6.2 13.6 8.8 12.2 13H7.8L6.4 8.8Z" fill="currentColor" />
      </svg>
    )
  }
  return (
    <span
      className={cx('event__icon event__card', event.type === 'red_card' ? 'event__card--red' : 'event__card--yellow')}
      aria-hidden="true"
    />
  )
}
