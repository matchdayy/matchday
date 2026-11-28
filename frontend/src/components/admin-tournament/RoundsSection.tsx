import { useState, type FormEvent } from 'react'
import { useCloseRound, useCreateRound, useDeleteRound, useRounds, useUpdateRound } from '../../api/hooks'
import type { Round, RoundInput } from '../../api/types'
import { ErrorState } from '../ErrorState'
import { Button, Card, EmptyState, Loading, StatusBadge } from '../ui'
import { ConfirmAction, Field, FormError, formatDateTime, fromLocalInput, toLocalInput } from '../admin'

// Туры турнира: номер, название, дедлайн составов, закрыт или нет.
export function RoundsSection({ tournamentId }: { tournamentId: number }) {
  const rounds = useRounds(tournamentId)
  const [creating, setCreating] = useState(false)

  const nextNumber = (rounds.data ?? []).reduce((max, round) => Math.max(max, round.number), 0) + 1

  return (
    <section className="section">
      <div className="section__header">
        <h2>Туры</h2>
        {!creating && rounds.data && (
          <Button variant="primary" onClick={() => setCreating(true)}>
            Создать тур
          </Button>
        )}
      </div>
      <div className="stack">
        {creating && (
          <Card>
            <CreateRound tournamentId={tournamentId} nextNumber={nextNumber} onDone={() => setCreating(false)} />
          </Card>
        )}
        {rounds.isPending && <Loading />}
        {rounds.isError && <ErrorState error={rounds.error} onRetry={() => rounds.refetch()} />}
        {rounds.data?.length === 0 && !creating && <EmptyState>Туров пока нет.</EmptyState>}
        {rounds.data && rounds.data.length > 0 && (
          <ul className="list">
            {rounds.data.map((round) => (
              <li key={round.id}>
                <RoundItem tournamentId={tournamentId} round={round} />
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  )
}

function CreateRound({ tournamentId, nextNumber, onDone }: { tournamentId: number; nextNumber: number; onDone: () => void }) {
  const create = useCreateRound(tournamentId)
  return (
    <RoundForm
      title="Новый тур"
      initial={{ number: nextNumber, title: `Тур ${nextNumber}`, deadline: '' }}
      submitLabel="Создать"
      pending={create.isPending}
      error={create.error}
      onSubmit={(input) => create.mutate(input, { onSuccess: onDone })}
      onCancel={onDone}
    />
  )
}

function RoundItem({ tournamentId, round }: { tournamentId: number; round: Round }) {
  const [editing, setEditing] = useState(false)
  const update = useUpdateRound(tournamentId)
  const remove = useDeleteRound(tournamentId)
  const close = useCloseRound(tournamentId)
  const closed = round.closed_at !== null

  if (editing) {
    return (
      <Card>
        <RoundForm
          title={`Изменить: ${round.title}`}
          initial={round}
          submitLabel="Сохранить"
          pending={update.isPending}
          error={update.error}
          onSubmit={(input) => update.mutate({ id: round.id, ...input }, { onSuccess: () => setEditing(false) })}
          onCancel={() => {
            update.reset()
            setEditing(false)
          }}
        />
      </Card>
    )
  }

  return (
    <Card className="admin-item">
      <div className="row">
        <p className="admin-item__title">
          {round.title} <span className="text-muted text-small">№{round.number}</span>
        </p>
        <StatusBadge tone={closed ? 'finished' : 'scheduled'}>{closed ? 'Закрыт' : 'Открыт'}</StatusBadge>
      </div>
      <p className="admin-item__meta">
        Дедлайн составов: {formatDateTime(round.deadline)}
        {round.closed_at && ` · закрыт ${formatDateTime(round.closed_at)}`}
      </p>
      {/* Закрытый тур сервер не даёт ни менять, ни удалять: очки по нему уже зафиксированы */}
      {closed ? (
        <p className="text-muted text-small">Закрыт, очки начислены</p>
      ) : (
        <div className="admin-actions">
          <Button onClick={() => setEditing(true)}>Изменить</Button>
          <ConfirmAction
            label="Удалить"
            question={`Удалить «${round.title}»?`}
            explanation="Матчи тура останутся в календаре без тура."
            confirmLabel="Удалить тур"
            pending={remove.isPending}
            error={remove.error}
            onConfirm={() => remove.mutate(round.id)}
          />
          <ConfirmAction
            label="Закрыть тур"
            danger={false}
            question={`Закрыть «${round.title}»?`}
            explanation={
              <>
                Сервер начислит фэнтези-очки по матчам тура и зафиксирует их. После закрытия очки больше
                не пересчитываются, даже если поправить события матча. Закрыть можно, когда в туре есть матчи
                и все они завершены или отменены.
              </>
            }
            pending={close.isPending}
            error={close.error}
            onConfirm={() => close.mutate(round.id)}
          />
        </div>
      )}
    </Card>
  )
}

type RoundFormProps = {
  title: string
  initial: RoundInput
  submitLabel: string
  pending: boolean
  error: Error | null
  onSubmit: (input: RoundInput) => void
  onCancel: () => void
}

function RoundForm({ title, initial, submitLabel, pending, error, onSubmit, onCancel }: RoundFormProps) {
  const [number, setNumber] = useState(String(initial.number))
  const [name, setName] = useState(initial.title)
  const [deadline, setDeadline] = useState(toLocalInput(initial.deadline))

  const submit = (event: FormEvent) => {
    event.preventDefault()
    onSubmit({ number: Number(number), title: name.trim(), deadline: fromLocalInput(deadline) })
  }

  return (
    <form className="admin-form" onSubmit={submit}>
      <h3 className="admin-form__title">{title}</h3>
      <div className="admin-form__fields">
        <Field label="Номер">
          <input
            className="input"
            type="number"
            inputMode="numeric"
            min={1}
            step={1}
            value={number}
            onChange={(e) => setNumber(e.target.value)}
            required
          />
        </Field>
        <Field label="Название">
          <input className="input" value={name} onChange={(e) => setName(e.target.value)} required maxLength={50} />
        </Field>
        <Field label="Дедлайн составов" hint="До этого времени зрители могут менять фэнтези-состав на тур">
          <input
            className="input"
            type="datetime-local"
            value={deadline}
            onChange={(e) => setDeadline(e.target.value)}
            required
          />
        </Field>
      </div>
      <FormError error={error} />
      <div className="admin-actions">
        <Button type="submit" variant="primary" disabled={pending}>
          {pending ? 'Сохраняем…' : submitLabel}
        </Button>
        <Button onClick={onCancel} disabled={pending}>
          Отмена
        </Button>
      </div>
    </form>
  )
}
