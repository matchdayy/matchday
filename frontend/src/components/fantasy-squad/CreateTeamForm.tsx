import { useState, type FormEvent } from 'react'
import { ApiError } from '../../api/client'
import { useCreateFantasyTeam } from '../../api/hooks'
import { Button } from '../ui'

// Как FantasyName в backend/app/schemas/fantasy.py
const MAX_NAME_LENGTH = 50

// Фэнтези-команды ещё нет — сначала название. Состав собирается уже внутри команды.
export function CreateTeamForm({ tournamentId }: { tournamentId: number }) {
  const [name, setName] = useState('')
  const create = useCreateFantasyTeam(tournamentId)

  const submit = (event: FormEvent) => {
    event.preventDefault()
    create.mutate(name.trim())
  }

  return (
    <form className="card squad-create" onSubmit={submit}>
      <h2>Своя фэнтези-команда</h2>
      <p className="text-muted">
        Придумайте название — его увидят в рейтинге. Потом соберёте состав из игроков турнира.
      </p>
      <label className="squad-create__field">
        <span className="squad-create__label">Название команды</span>
        <input
          className="input"
          value={name}
          maxLength={MAX_NAME_LENGTH}
          autoComplete="off"
          onChange={(e) => {
            setName(e.target.value)
            create.reset()
          }}
        />
      </label>
      {create.isError && (
        <p className="state state--error" role="alert">
          {create.error instanceof ApiError ? create.error.detail : 'Не удалось создать команду. Попробуйте ещё раз.'}
        </p>
      )}
      <Button type="submit" variant="primary" block disabled={!name.trim() || create.isPending}>
        {create.isPending ? 'Создаём…' : 'Создать'}
      </Button>
    </form>
  )
}
