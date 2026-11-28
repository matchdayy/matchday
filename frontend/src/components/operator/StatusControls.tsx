import { useState } from 'react'
import { useChangeStatus } from '../../api/hooks'
import type { Match, MatchStatus } from '../../api/types'
import { ErrorState } from '../ErrorState'
import { Button } from '../ui'
import { ConfirmPanel } from './ConfirmPanel'

type Action = { label: string; to: MatchStatus; primary?: boolean }

// Кнопки статуса — по таблице из задачи. У завершённого и отменённого матча кнопок нет.
// Переходы проверяет и сервер: scheduled → live, live → paused/finished, paused → live/finished.
const STATUS_ACTIONS: Record<MatchStatus, Action[]> = {
  scheduled: [{ label: 'Начать матч', to: 'live', primary: true }],
  live: [
    { label: 'Перерыв', to: 'paused' },
    { label: 'Завершить', to: 'finished' },
  ],
  paused: [
    { label: 'Продолжить', to: 'live', primary: true },
    { label: 'Завершить', to: 'finished' },
  ],
  finished: [],
  cancelled: [],
}

type Props = {
  match: Match
  // Пока открыт мастер события, менять статус нельзя
  disabled?: boolean
}

export function StatusControls({ match, disabled = false }: Props) {
  const changeStatus = useChangeStatus(match.id)
  const [confirmingFinish, setConfirmingFinish] = useState(false)
  const actions = STATUS_ACTIONS[match.status]

  if (actions.length === 0) return null

  const change = (status: MatchStatus) =>
    changeStatus.mutate(status, { onSuccess: () => setConfirmingFinish(false) })

  if (confirmingFinish) {
    const score = match.score ? `${match.score.home}:${match.score.away}` : '0:0'
    return (
      <>
        <ConfirmPanel
          title="Завершить матч?"
          confirmLabel="Завершить"
          busy={changeStatus.isPending}
          onConfirm={() => change('finished')}
          onCancel={() => {
            changeStatus.reset()
            setConfirmingFinish(false)
          }}
        >
          <p>
            Итоговый счёт {match.home_team.name} — {match.away_team.name} · {score}. Вернуть матч в игру
            будет нельзя.
          </p>
        </ConfirmPanel>
        {changeStatus.isError && <ErrorState error={changeStatus.error} title="Не сохранилось" />}
      </>
    )
  }

  return (
    <div className="stack">
      <div className={actions.length === 1 ? 'op-row op-row--single' : 'op-row'}>
        {actions.map((action) => (
          <Button
            key={action.to}
            variant={action.primary ? 'primary' : 'secondary'}
            disabled={disabled || changeStatus.isPending}
            onClick={() => (action.to === 'finished' ? setConfirmingFinish(true) : change(action.to))}
          >
            {changeStatus.isPending && changeStatus.variables === action.to ? 'Сохраняем…' : action.label}
          </Button>
        ))}
      </div>
      {changeStatus.isError && (
        <ErrorState
          error={changeStatus.error}
          title="Не сохранилось"
          onRetry={() => changeStatus.variables && change(changeStatus.variables)}
        />
      )}
    </div>
  )
}
