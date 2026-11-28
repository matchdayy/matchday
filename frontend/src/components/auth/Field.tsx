import { useId, type InputHTMLAttributes, type ReactNode } from 'react'
import { cx } from '../ui'

type Props = InputHTMLAttributes<HTMLInputElement> & {
  label: ReactNode
  // Подсказка под полем, пока нет ошибки: «Не короче 8 символов»
  hint?: ReactNode
  error?: string | null
}

// Поле формы: подпись, ввод и под ним подсказка или ошибка.
// Ошибка связана с полем через aria-describedby — экранная читалка прочитает её вместе с полем.
export function Field({ label, hint, error, className, ...input }: Props) {
  const id = useId()
  const noteId = `${id}-note`
  const note = error ?? hint

  return (
    <div className="auth-field">
      <label htmlFor={id} className="auth-field__label">
        {label}
      </label>
      <input
        id={id}
        className={cx('input', error && 'input--invalid', className)}
        aria-invalid={error ? true : undefined}
        aria-describedby={note ? noteId : undefined}
        {...input}
      />
      {note && (
        <p id={noteId} className={cx('auth-field__note', error && 'auth-field__note--error')}>
          {note}
        </p>
      )}
    </div>
  )
}
