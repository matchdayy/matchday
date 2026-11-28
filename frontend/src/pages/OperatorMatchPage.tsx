// Экран оператора: ведение матча с телефона у поля. Через него в систему попадают
// все данные матча, из них считаются счёт, таблица и статистика.
// Вход проверяет RequireRole в App.tsx: сюда попадают только оператор и администратор.
//
// Новые события идут через офлайн-очередь (api/offlineQueue.ts): сначала в память телефона,
// потом на сервер. Счёт на экране — всегда из ответа сервера, сами мы его не считаем.

import { useState } from 'react'
import { Link, useParams } from 'react-router'
import { useMatch, useUpdateEvent } from '../api/hooks'
import { useEventQueue } from '../api/offlineQueue'
import type { Match, MatchEvent } from '../api/types'
import { ErrorState } from '../components/ErrorState'
import { CardWizard } from '../components/operator/CardWizard'
import { EventFeed } from '../components/operator/EventFeed'
import { GoalWizard } from '../components/operator/GoalWizard'
import { ScoreHeader } from '../components/operator/ScoreHeader'
import { StatusControls } from '../components/operator/StatusControls'
import type { EventInput } from '../components/operator/matchHelpers'
import '../components/operator/operator.css'
import { useGameClock } from '../components/operator/useGameClock'
import { OfflineBanner } from '../components/operator-offline/OfflineBanner'
import { Button, Card, Loading } from '../components/ui'

// main — счёт, кнопки и лента; goal и card — мастер нового события или исправления (event задан)
type Mode = { kind: 'main' } | { kind: 'goal' | 'card'; event?: MatchEvent }

export function OperatorMatchPage() {
  const id = Number(useParams().id)
  const match = useMatch(id)
  const queue = useEventQueue(id)
  const updateEvent = useUpdateEvent(id)
  const [mode, setMode] = useState<Mode>({ kind: 'main' })
  const clock = useGameClock(match.data?.clock ?? null, match.dataUpdatedAt)

  // Без связи опрос матча не проходит, но последние данные остаются на экране —
  // ошибку показываем, только если показать нечего.
  if (!match.data) {
    if (match.isError) return <ErrorState error={match.error} onRetry={() => match.refetch()} />
    return <Loading />
  }

  const data = match.data
  const ended = data.status === 'finished' || data.status === 'cancelled'
  const canAddEvents = data.status === 'live' || data.status === 'paused'
  // Ошибку в ленте завершённого матча исправить можно: сервер пересчитает счёт и таблицу,
  // а фэнтези-очки закрытого тура останутся прежними. Отменённый матч — только просмотр.
  const canCorrect = data.status !== 'cancelled'

  const open = (next: Mode) => {
    updateEvent.reset()
    setMode(next)
    window.scrollTo({ top: 0 })
  }
  const close = () => open({ kind: 'main' })

  const save = (input: EventInput) => {
    if (mode.kind !== 'main' && mode.event) {
      updateEvent.mutate({ id: mode.event.id, ...input }, { onSuccess: close })
      return
    }
    // Одной строкой: событие уходит в очередь, client_id она подставит сама
    queue.enqueue(input)
    close()
  }

  const wizardOpen = mode.kind !== 'main' && canCorrect
  const wizardProps = {
    match: data,
    event: mode.kind !== 'main' ? mode.event : undefined,
    // Минута по игровому времени в момент открытия мастера
    defaultMinute: clock?.minute ?? 0,
    saving: updateEvent.isPending,
    error: updateEvent.error,
    onSave: save,
    onCancel: close,
  }

  return (
    <div className="op">
      <ScoreHeader match={data} clock={clock} />
      <OfflineBanner
        pendingCount={queue.pending.length}
        offline={queue.offline}
        sending={queue.sending}
        onFlush={() => void queue.flush()}
        error={queue.lastError}
        onDismissError={queue.dismissError}
      />

      {wizardOpen && mode.kind === 'goal' && <GoalWizard key={mode.event?.id ?? 'new'} {...wizardProps} />}
      {wizardOpen && mode.kind === 'card' && <CardWizard key={mode.event?.id ?? 'new'} {...wizardProps} />}

      {!wizardOpen && (
        <>
          {ended ? <EndedNote match={data} /> : <StatusControls match={data} />}
          <section aria-labelledby="op-feed-title">
            <h2 id="op-feed-title">Лента</h2>
            <EventFeed
              match={data}
              pending={queue.pending}
              readOnly={!canCorrect}
              onEdit={(event) => open({ kind: event.type === 'goal' ? 'goal' : 'card', event })}
            />
          </section>
          {!ended && (
            <div className="op-actions">
              {!canAddEvents && <p className="op-actions__hint">Начните матч, чтобы добавлять события</p>}
              <div className="op-row">
                <Button variant="primary" disabled={!canAddEvents} onClick={() => open({ kind: 'goal' })}>
                  + Гол
                </Button>
                <Button disabled={!canAddEvents} onClick={() => open({ kind: 'card' })}>
                  + Карточка
                </Button>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  )
}

// Завершённый или отменённый матч: итог и лента, новых событий и смены статуса нет.
function EndedNote({ match }: { match: Match }) {
  return (
    <Card>
      <div className="stack">
        {match.status === 'finished' ? (
          <p>
            <strong>Матч завершён.</strong> Итоговый счёт{' '}
            {match.score ? `${match.score.home}:${match.score.away}` : '0:0'}.
          </p>
        ) : (
          <p>
            <strong>Матч отменён.</strong>
          </p>
        )}
        {match.status === 'finished' ? (
          <p className="text-muted">
            Новые события не добавляются. Ошибку в ленте можно исправить или удалить — счёт и таблица
            пересчитаются, а очки закрытого тура фэнтези не изменятся.
          </p>
        ) : (
          <p className="text-muted">Экран только для чтения: события больше не добавляются.</p>
        )}
        <Link to={`/matches/${match.id}`}>Страница матча для зрителей</Link>
      </div>
    </Card>
  )
}
