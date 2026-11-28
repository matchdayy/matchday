import { useState, type ReactNode } from 'react'
import { Button } from '../ui'
import { FormError } from './FormError'

type Props = {
  // Подпись кнопки, которая открывает подтверждение: «Удалить», «Закрыть тур»
  label: string
  question: ReactNode
  // Что произойдёт и можно ли это отменить
  explanation?: ReactNode
  confirmLabel?: string
  danger?: boolean
  pending: boolean
  error: Error | null
  onConfirm: () => void
}

// Подтверждение прямо на странице, а не window.confirm: на телефоне системное окно
// легко закрыть не глядя, а здесь видно, что именно случится.
export function ConfirmAction({
  label,
  question,
  explanation,
  confirmLabel = label,
  danger = true,
  pending,
  error,
  onConfirm,
}: Props) {
  const [open, setOpen] = useState(false)

  if (!open) {
    return (
      <Button className={danger ? 'admin-danger' : undefined} onClick={() => setOpen(true)}>
        {label}
      </Button>
    )
  }

  return (
    <div className="confirm" role="group" aria-label={label}>
      <p className="confirm__question">{question}</p>
      {explanation && <p>{explanation}</p>}
      <FormError error={error} />
      <div className="admin-actions">
        <Button variant="primary" className={danger ? 'admin-danger' : undefined} disabled={pending} onClick={onConfirm}>
          {pending ? 'Подождите…' : confirmLabel}
        </Button>
        <Button onClick={() => setOpen(false)} disabled={pending}>
          Отмена
        </Button>
      </div>
    </div>
  )
}
