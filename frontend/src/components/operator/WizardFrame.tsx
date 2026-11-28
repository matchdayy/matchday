import { useEffect, type ReactNode } from 'react'
import { ApiError } from '../../api/client'
import { Button } from '../ui'

type Props = {
  step: number
  steps: number
  title: string
  children: ReactNode
  // На первом шаге — «Отмена», дальше — «Назад»
  onBack: () => void
  // Только на последнем шаге
  save?: { label: string; onClick: () => void; disabled?: boolean; hint?: string }
  saving?: boolean
  error?: Error | null
  // Исправляем уже сохранённое событие, а не добавляем новое
  editing?: boolean
}

// Один шаг мастера: один вопрос на экран, кнопки «Назад» и «Сохранить» внизу,
// под большим пальцем. Если запрос не прошёл, введённое остаётся на месте,
// а «Сохранить» превращается в «Повторить».
export function WizardFrame({
  step,
  steps,
  title,
  children,
  onBack,
  save,
  saving = false,
  error = null,
  editing = false,
}: Props) {
  // Новый шаг — новый вопрос: показываем его с начала, а не с места прокрутки прошлого.
  // Фигурные скобки обязательны: в свежем Chrome window.scrollTo возвращает Promise,
  // React принимает его за функцию очистки и роняет весь экран при закрытии мастера.
  useEffect(() => {
    window.scrollTo({ top: 0 })
  }, [step])

  return (
    <section className="op-step" aria-label={title}>
      <div>
        <p className="op-step__progress">
          {editing ? `Исправление · шаг ${step} из ${steps}` : `Шаг ${step} из ${steps}`}
        </p>
        <h2 className="op-step__title">{title}</h2>
      </div>
      {children}
      <div className="op-actions">
        {/* Ошибка — прямо над кнопками, чтобы её не пришлось искать прокруткой */}
        {error && (
          <p className="op-actions__error" role="alert">
            Не сохранилось. {error instanceof ApiError ? error.detail : 'Попробуйте ещё раз.'}
          </p>
        )}
        {save?.hint && save.disabled && <p className="op-actions__hint">{save.hint}</p>}
        <div className={save ? 'op-row' : 'op-row op-row--single'}>
          <Button onClick={onBack} disabled={saving}>
            {step === 1 ? 'Отмена' : 'Назад'}
          </Button>
          {save && (
            <Button variant="primary" onClick={save.onClick} disabled={save.disabled || saving}>
              {saving ? 'Сохраняем…' : error ? 'Повторить' : save.label}
            </Button>
          )}
        </div>
      </div>
    </section>
  )
}
