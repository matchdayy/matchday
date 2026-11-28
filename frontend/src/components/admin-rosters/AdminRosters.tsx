// Блок «Команды и игроки» на странице администрирования турнира (#58).
// Встраивается одной строкой: <AdminRosters tournamentId={id} />.

import { useState, type FormEvent } from 'react'
import { useCreateTeam, useDeleteTeam, useTournamentTeams, useUpdateTeam } from '../../api/hooks'
import type { TeamListItem } from '../../api/types'
import { ErrorState } from '../ErrorState'
import { Button, Card, EmptyState, Loading } from '../ui'
import { ConfirmAction, Field, FormError } from '../admin'
import { TeamRoster } from './TeamRoster'

export function AdminRosters({ tournamentId }: { tournamentId: number }) {
  const teams = useTournamentTeams(tournamentId)
  const [creating, setCreating] = useState(false)

  return (
    <section className="section" id="rosters">
      <div className="section__header">
        <h2>Команды и игроки</h2>
        {!creating && teams.data && (
          <Button variant="primary" onClick={() => setCreating(true)}>
            Добавить команду
          </Button>
        )}
      </div>
      <div className="stack">
        {creating && (
          <Card>
            <CreateTeam tournamentId={tournamentId} onDone={() => setCreating(false)} />
          </Card>
        )}
        {teams.isPending && <Loading />}
        {teams.isError && <ErrorState error={teams.error} onRetry={() => teams.refetch()} />}
        {teams.data?.length === 0 && !creating && <EmptyState>Команд пока нет.</EmptyState>}
        {teams.data && teams.data.length > 0 && (
          <ul className="list">
            {teams.data.map((team) => (
              <li key={team.id}>
                <TeamItem tournamentId={tournamentId} team={team} />
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  )
}

function CreateTeam({ tournamentId, onDone }: { tournamentId: number; onDone: () => void }) {
  const create = useCreateTeam(tournamentId)
  return (
    <TeamNameForm
      title="Новая команда"
      initial=""
      submitLabel="Добавить"
      pending={create.isPending}
      error={create.error}
      onSubmit={(name) => create.mutate({ name }, { onSuccess: onDone })}
      onCancel={onDone}
    />
  )
}

function TeamItem({ tournamentId, team }: { tournamentId: number; team: TeamListItem }) {
  const [renaming, setRenaming] = useState(false)
  const [expanded, setExpanded] = useState(false)
  const update = useUpdateTeam(tournamentId)
  const remove = useDeleteTeam(tournamentId)

  return (
    <Card className="admin-item">
      {renaming ? (
        <TeamNameForm
          title="Переименовать команду"
          initial={team.name}
          submitLabel="Сохранить"
          pending={update.isPending}
          error={update.error}
          onSubmit={(name) => update.mutate({ id: team.id, name }, { onSuccess: () => setRenaming(false) })}
          onCancel={() => {
            update.reset()
            setRenaming(false)
          }}
        />
      ) : (
        <>
          <p className="admin-item__title">{team.name}</p>
          <p className="admin-item__meta">Игроков: {team.players_count}</p>
          <div className="admin-actions">
            <Button onClick={() => setExpanded(!expanded)} aria-expanded={expanded}>
              {expanded ? 'Скрыть состав' : 'Состав'}
            </Button>
            <Button onClick={() => setRenaming(true)}>Переименовать</Button>
            <ConfirmAction
              label="Удалить"
              question={`Удалить команду «${team.name}» вместе с составом?`}
              explanation="Команду с матчами удалить нельзя — сначала уберите её матчи из календаря."
              confirmLabel="Удалить команду"
              pending={remove.isPending}
              error={remove.error}
              onConfirm={() => remove.mutate(team.id)}
            />
          </div>
        </>
      )}
      {expanded && <TeamRoster tournamentId={tournamentId} teamId={team.id} />}
    </Card>
  )
}

type TeamNameFormProps = {
  title: string
  initial: string
  submitLabel: string
  pending: boolean
  error: Error | null
  onSubmit: (name: string) => void
  onCancel: () => void
}

function TeamNameForm({ title, initial, submitLabel, pending, error, onSubmit, onCancel }: TeamNameFormProps) {
  const [name, setName] = useState(initial)

  const submit = (event: FormEvent) => {
    event.preventDefault()
    onSubmit(name.trim())
  }

  return (
    <form className="admin-form" onSubmit={submit}>
      <h3 className="admin-form__title">{title}</h3>
      <Field label="Название">
        <input className="input" value={name} onChange={(e) => setName(e.target.value)} required maxLength={100} />
      </Field>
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
