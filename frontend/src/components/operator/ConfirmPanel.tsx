import type { ReactNode } from 'react'
import { Button } from '../ui'

type Props = {
  title: string
  children?: ReactNode
  confirmLabel: string
  onConfirm: () => void
  onCancel: () => void
  busy?: boolean
}

// Подтверждение необратимого действия прямо на экране, без всплывающего окна:
// «Отмена» слева, красная кнопка справа — под большим пальцем правой руки.
export function ConfirmPanel({ title, children, confirmLabel, onConfirm, onCancel, busy = false }: Props) {
  return (
    <div className="op-confirm" role="alertdialog" aria-label={title}>
      <p className="op-confirm__title">{title}</p>
      {children}
      <div className="op-row">
        <Button onClick={onCancel} disabled={busy}>
          Отмена
        </Button>
        <Button className="op-button--danger" onClick={onConfirm} disabled={busy}>
          {busy ? 'Сохраняем…' : confirmLabel}
        </Button>
      </div>
    </div>
  )
}
