import { useState, type FormEvent } from 'react'
import type { Tournament, TournamentInput } from '../../api/types'
import { Button, formatSport } from '../ui'
import { Field, FormError } from '../admin'

// Коды видов спорта, которые умеет подписывать formatSport. Незнакомый код турнира
// из базы тоже попадёт в список, чтобы при правке он не потерялся.
const SPORTS = ['football', 'futsal', 'basketball', 'volleyball', 'hockey']

type Props = {
  title?: string
  initial?: Tournament
  submitLabel: string
  pending: boolean
  error: Error | null
  onSubmit: (input: TournamentInput) => void
  onCancel: () => void
}

// Форма турнира: название, вид спорта, даты начала и конца. Общая для создания и правки.
export function TournamentForm({ title, initial, submitLabel, pending, error, onSubmit, onCancel }: Props) {
  const [name, setName] = useState(initial?.name ?? '')
  const [sport, setSport] = useState(initial?.sport ?? 'football')
  const [startDate, setStartDate] = useState(initial?.start_date ?? '')
  const [endDate, setEndDate] = useState(initial?.end_date ?? '')
  const sports = SPORTS.includes(sport) ? SPORTS : [...SPORTS, sport]

  const submit = (event: FormEvent) => {
    event.preventDefault()
    onSubmit({ name: name.trim(), sport, start_date: startDate, end_date: endDate })
  }

  return (
    <form className="admin-form" onSubmit={submit}>
      {title && <h3 className="admin-form__title">{title}</h3>}
      <div className="admin-form__fields">
        <Field label="Название">
          <input className="input" value={name} onChange={(e) => setName(e.target.value)} required maxLength={200} />
        </Field>
        <Field label="Вид спорта">
          <select className="input" value={sport} onChange={(e) => setSport(e.target.value)}>
            {sports.map((code) => (
              <option key={code} value={code}>
                {formatSport(code)}
              </option>
            ))}
          </select>
        </Field>
        <Field label="Начало">
          <input className="input" type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)} required />
        </Field>
        <Field label="Конец">
          <input className="input" type="date" value={endDate} onChange={(e) => setEndDate(e.target.value)} required />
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
