import { useState, type FormEvent, type KeyboardEvent } from 'react'
import { useCreatePlayer, useDeletePlayer, useFantasyPlayers, useTeam, useUpdatePlayer } from '../../api/hooks'
import type { PlayerCreate, TeamPlayer } from '../../api/types'
import { ErrorState } from '../ErrorState'
import { Button, EmptyState, Loading } from '../ui'
import { ConfirmAction, Field, FormError } from '../admin'

const MIN_PRICE = 1
const MAX_PRICE = 20
const DEFAULT_PRICE = 5

// Позиция на бэкенде — свободный текст: в разных видах спорта они разные.
// Подсказки только ускоряют ввод, написать можно что угодно.
const POSITION_HINTS = ['GK', 'DEF', 'MID', 'FWD', 'вратарь', 'защитник', 'полузащитник', 'нападающий']

type Props = { tournamentId: number; teamId: number }

// Состав команды: номер, имя, позиция, цена в фэнтези. Цена меняется прямо в строке.
// В ответе команды цены нет — она приходит в списке игроков фэнтези турнира.
export function TeamRoster({ tournamentId, teamId }: Props) {
  const team = useTeam(teamId)
  const fantasyPlayers = useFantasyPlayers(tournamentId)
  const [adding, setAdding] = useState(false)

  if (team.isPending) return <Loading label="Загружаем состав…" />
  if (team.isError) return <ErrorState error={team.error} onRetry={() => team.refetch()} />

  const prices = new Map(fantasyPlayers.data?.map((player) => [player.id, player.price]))

  return (
    <div className="stack">
      {team.data.players.length === 0 ? (
        <EmptyState>Игроков пока нет.</EmptyState>
      ) : (
        <div>
          <div className="roster__head" aria-hidden="true">
            <span>№</span>
            <span>Игрок</span>
            <span>Цена</span>
          </div>
          <ul className="roster">
            {team.data.players.map((player) => (
              <PlayerRow key={player.id} tournamentId={tournamentId} player={player} price={prices.get(player.id)} />
            ))}
          </ul>
        </div>
      )}
      {fantasyPlayers.isError && <p className="text-danger text-small">Не удалось загрузить цены игроков.</p>}
      {adding ? (
        <AddPlayer tournamentId={tournamentId} teamId={teamId} onDone={() => setAdding(false)} />
      ) : (
        <div>
          <Button onClick={() => setAdding(true)}>Добавить игрока</Button>
        </div>
      )}
    </div>
  )
}

function AddPlayer({ tournamentId, teamId, onDone }: Props & { onDone: () => void }) {
  const create = useCreatePlayer(tournamentId)
  return (
    <PlayerForm
      title="Новый игрок"
      initial={{ full_name: '', number: null, position: null, price: DEFAULT_PRICE }}
      withPrice
      submitLabel="Добавить"
      pending={create.isPending}
      error={create.error}
      onSubmit={(fields) => create.mutate({ team_id: teamId, ...fields }, { onSuccess: onDone })}
      onCancel={onDone}
    />
  )
}

type PlayerRowProps = { tournamentId: number; player: TeamPlayer; price: number | undefined }

function PlayerRow({ tournamentId, player, price }: PlayerRowProps) {
  const [editing, setEditing] = useState(false)
  const update = useUpdatePlayer(tournamentId)
  const remove = useDeletePlayer(tournamentId)

  return (
    <li className="roster__row">
      <span className="roster__number">{player.number ?? '—'}</span>
      <div>
        <p className="roster__name">{player.full_name}</p>
        {player.position && <p className="text-muted text-small">{player.position}</p>}
      </div>
      {price === undefined ? (
        <span className="text-muted">—</span>
      ) : (
        // key: после сохранения сервер вернёт новую цену — поле начнёт с неё заново
        <PriceInput key={price} tournamentId={tournamentId} player={player} price={price} />
      )}
      <div className="roster__extra">
        {editing ? (
          <PlayerForm
            title={`Изменить: ${player.full_name}`}
            initial={player}
            submitLabel="Сохранить"
            pending={update.isPending}
            error={update.error}
            onSubmit={(fields) => update.mutate({ id: player.id, ...fields }, { onSuccess: () => setEditing(false) })}
            onCancel={() => {
              update.reset()
              setEditing(false)
            }}
          />
        ) : (
          <div className="admin-actions">
            <Button onClick={() => setEditing(true)}>Изменить</Button>
            <ConfirmAction
              label="Удалить"
              question={`Удалить игрока ${player.full_name}?`}
              explanation="Игрока с событиями в матчах или фэнтези-очками удалить нельзя."
              confirmLabel="Удалить игрока"
              pending={remove.isPending}
              error={remove.error}
              onConfirm={() => remove.mutate(player.id)}
            />
          </div>
        )}
      </div>
    </li>
  )
}

// Цена сохраняется, когда поле теряет фокус или нажат Enter. Неверное число на сервер не уходит.
function PriceInput({ tournamentId, player, price }: { tournamentId: number; player: TeamPlayer; price: number }) {
  const [value, setValue] = useState(String(price))
  const update = useUpdatePlayer(tournamentId)
  const parsed = Number(value)
  const valid = Number.isInteger(parsed) && parsed >= MIN_PRICE && parsed <= MAX_PRICE

  const save = () => {
    if (!valid || parsed === price || update.isPending) return
    update.mutate({ id: player.id, price: parsed })
  }

  const onKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === 'Enter') {
      event.preventDefault()
      save()
    }
  }

  return (
    <div className="roster__price">
      <input
        className="input"
        type="number"
        inputMode="numeric"
        min={MIN_PRICE}
        max={MAX_PRICE}
        step={1}
        value={value}
        aria-label={`Цена: ${player.full_name}`}
        aria-invalid={!valid}
        onChange={(e) => setValue(e.target.value)}
        onBlur={save}
        onKeyDown={onKeyDown}
        disabled={update.isPending}
      />
      {!valid && <span className="text-danger text-small">от 1 до 20</span>}
      {update.isPending && <span className="text-muted text-small">Сохраняем…</span>}
      {update.error && <FormError error={update.error} />}
    </div>
  )
}

type PlayerFields = Omit<PlayerCreate, 'team_id' | 'photo_url'>

type PlayerFormProps = {
  title: string
  initial: { full_name: string; number: number | null; position: string | null; price?: number }
  // Цену нового игрока задаём в форме, у существующего она меняется в строке состава
  withPrice?: boolean
  submitLabel: string
  pending: boolean
  error: Error | null
  onSubmit: (fields: PlayerFields) => void
  onCancel: () => void
}

function PlayerForm({ title, initial, withPrice = false, submitLabel, pending, error, onSubmit, onCancel }: PlayerFormProps) {
  const [fullName, setFullName] = useState(initial.full_name)
  const [number, setNumber] = useState(initial.number === null ? '' : String(initial.number))
  const [position, setPosition] = useState(initial.position ?? '')
  const [price, setPrice] = useState(String(initial.price ?? DEFAULT_PRICE))

  const submit = (event: FormEvent) => {
    event.preventDefault()
    const fields: PlayerFields = {
      full_name: fullName.trim(),
      number: number === '' ? null : Number(number),
      position: position.trim() || null,
    }
    onSubmit(withPrice ? { ...fields, price: Number(price) } : fields)
  }

  return (
    <form className="admin-form" onSubmit={submit}>
      <h3 className="admin-form__title">{title}</h3>
      <div className="admin-form__fields">
        <Field label="Имя и фамилия">
          <input
            className="input"
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            required
            maxLength={150}
          />
        </Field>
        <Field label="Номер" hint="От 0 до 99, можно оставить пустым">
          <input
            className="input"
            type="number"
            inputMode="numeric"
            min={0}
            max={99}
            step={1}
            value={number}
            onChange={(e) => setNumber(e.target.value)}
          />
        </Field>
        <Field label="Позиция">
          <input
            className="input"
            list="admin-position-hints"
            value={position}
            onChange={(e) => setPosition(e.target.value)}
            maxLength={30}
          />
        </Field>
        {withPrice && (
          <Field label="Цена в фэнтези" hint="Целое число от 1 до 20">
            <input
              className="input"
              type="number"
              inputMode="numeric"
              min={MIN_PRICE}
              max={MAX_PRICE}
              step={1}
              value={price}
              onChange={(e) => setPrice(e.target.value)}
              required
            />
          </Field>
        )}
      </div>
      <datalist id="admin-position-hints">
        {POSITION_HINTS.map((hint) => (
          <option key={hint} value={hint} />
        ))}
      </datalist>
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
