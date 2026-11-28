import type { ButtonHTMLAttributes } from 'react'
import { cx } from './cx'

type Props = ButtonHTMLAttributes<HTMLButtonElement> & {
  // primary — зелёная заливка для главного действия на экране, secondary — обводка для остальных.
  // Неактивная кнопка (disabled) у обеих разновидностей серая.
  variant?: 'primary' | 'secondary'
  // На всю ширину — удобно на телефоне внизу формы
  block?: boolean
}

export function Button({ variant = 'secondary', block = false, type = 'button', className, ...rest }: Props) {
  return (
    <button
      type={type}
      className={cx('button', variant === 'primary' && 'button--primary', block && 'button--block', className)}
      {...rest}
    />
  )
}
