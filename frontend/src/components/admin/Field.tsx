import type { ReactNode } from 'react'

type Props = {
  label: ReactNode
  // Поле ввода внутри подписи: так нажатие на подпись ставит курсор в поле
  children: ReactNode
  hint?: ReactNode
}

export function Field({ label, children, hint }: Props) {
  return (
    <label className="field">
      <span className="field__label">{label}</span>
      {children}
      {hint && <span className="field__hint">{hint}</span>}
    </label>
  )
}
