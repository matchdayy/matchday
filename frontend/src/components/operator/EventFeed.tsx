import { useState } from 'react'
import { useDeleteEvent } from '../../api/hooks'
import type { PendingEvent } from '../../api/offlineQueue'
import type { EventType, Match, MatchEvent, PlayerShort } from '../../api/types'
import { ErrorState } from '../ErrorState'
import { Button, EmptyState, cx } from '../ui'
import { ConfirmPanel } from './ConfirmPanel'
import { EVENT_LABELS, findPlayer, opponentId, playerLabel, teamOf } from './matchHelpers'

type Props = {
  match: Match
  // События из офлайн-очереди: ещё не дошли до сервера
  pending: PendingEvent[]
  readOnly: boolean
  onEdit: (event: MatchEvent) => void
}

type FeedItem =
  | { kind: 'saved'; key: string; minute: number; order: number; event: MatchEvent }
  | { kind: 'pending'; key: string; minute: number; order: number; event: PendingEvent }

// Новые сверху: по минуте, при равной минуте — позже добавленное выше.
// Неотправленные идут после сохранённых, поэтому при равной минуте они выше.
function feedItems(match: Match, pending: PendingEvent[]): FeedItem[] {
  // Событие уже дошло, а из очереди ещё не убрано — второй раз не показываем
  const saved = new Set(match.events.map((e) => e.client_id).filter(Boolean))
  const items: FeedItem[] = [
    ...match.events.map((event, order) => ({
      kind: 'saved' as const,
      key: `e${event.id}`,
      minute: event.minute,
      order,
      event,
    })),
    ...pending
      .filter((event) => !saved.has(event.client_id))
      .map((event, index) => ({
        kind: 'pending' as const,
        key: event.client_id,
        minute: event.minute ?? 0,
        order: match.events.length + index,
        event,
      })),
  ]
  return items.sort((a, b) => b.minute - a.minute || b.order - a.order)
}

export function EventFeed({ match, pending, readOnly, onEdit }: Props) {
  const items = feedItems(match, pending)

  if (items.length === 0) return <EmptyState>Событий пока нет.</EmptyState>

  return (
    <ul className="op-feed" aria-label="Лента событий">
      {items.map((item) =>
        item.kind === 'saved' ? (
          <SavedEvent key={item.key} match={match} event={item.event} readOnly={readOnly} onEdit={onEdit} />
        ) : (
          <PendingItem key={item.key} match={match} event={item.event} />
        ),
      )}
    </ul>
  )
}

type EventLineProps = {
  match: Match
  minute: number | undefined
  type: EventType
  isOwnGoal: boolean
  player: PlayerShort | undefined
  assist: PlayerShort | null | undefined
  teamId: number | undefined
}

function EventLine({ match, minute, type, isOwnGoal, player, assist, teamId }: EventLineProps) {
  return (
    <div className="op-event__line">
      <span className="op-event__minute">{minute ?? '—'}′</span>
      <span className="op-event__text">
        <span className="op-event__title">
          {type !== 'goal' && <span className={`op-card-icon op-card-icon--${type}`} aria-hidden="true" />}
          {isOwnGoal ? 'Автогол' : EVENT_LABELS[type]}
          {player && ` · ${playerLabel(player)}`}
        </span>
        {teamId !== undefined && (
          <span className="op-event__team">
            {teamOf(match, teamId).name}
            {/* У автогола team_id — команда игрока, а гол засчитан сопернику */}
            {isOwnGoal && ` · в пользу ${teamOf(match, opponentId(match, teamId)).name}`}
          </span>
        )}
        {assist && <span className="op-event__assist">Передача: {playerLabel(assist)}</span>}
      </span>
    </div>
  )
}

type SavedEventProps = { match: Match; event: MatchEvent; readOnly: boolean; onEdit: (event: MatchEvent) => void }

function SavedEvent({ match, event, readOnly, onEdit }: SavedEventProps) {
  const deleteEvent = useDeleteEvent(match.id)
  const [confirming, setConfirming] = useState(false)

  return (
    <li className="op-event">
      <EventLine
        match={match}
        minute={event.minute}
        type={event.type}
        isOwnGoal={event.is_own_goal}
        player={event.player}
        assist={event.assist}
        teamId={event.team_id}
      />
      {!readOnly && !confirming && (
        <div className="op-row">
          <Button onClick={() => onEdit(event)}>Исправить</Button>
          <Button onClick={() => setConfirming(true)}>Удалить</Button>
        </div>
      )}
      {!readOnly && confirming && (
        <ConfirmPanel
          title="Удалить событие?"
          confirmLabel="Удалить"
          busy={deleteEvent.isPending}
          onCancel={() => {
            deleteEvent.reset()
            setConfirming(false)
          }}
          onConfirm={() => deleteEvent.mutate(event.id)}
        >
          <p>Счёт пересчитается по оставшимся событиям.</p>
        </ConfirmPanel>
      )}
      {deleteEvent.isError && (
        <ErrorState error={deleteEvent.error} title="Не сохранилось" onRetry={() => deleteEvent.mutate(event.id)} />
      )}
    </li>
  )
}

function PendingItem({ match, event }: { match: Match; event: PendingEvent }) {
  const player = findPlayer(match, event.player_id)
  const assist = event.assist_player_id ? findPlayer(match, event.assist_player_id) : null
  const isHome = player !== undefined && match.home_players.some((p) => p.id === player.id)
  const teamId = player && (isHome ? match.home_team.id : match.away_team.id)

  return (
    <li className={cx('op-event', 'op-event--pending')}>
      <EventLine
        match={match}
        minute={event.minute}
        type={event.type}
        isOwnGoal={event.is_own_goal ?? false}
        player={player}
        assist={assist}
        teamId={teamId}
      />
      <span className="op-event__pending">Ждёт связи — в счёте появится после отправки</span>
    </li>
  )
}
