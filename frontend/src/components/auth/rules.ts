// Правила регистрации — те же, что в backend/app/routers/auth.py. На фронтенде они только
// для подсказок до отправки: окончательно проверяет сервер, и его текст ошибки главнее.

import { ApiError } from '../../api/client'

export const MIN_PASSWORD_LENGTH = 8
// bcrypt на бэкенде учитывает только первые 72 байта, а русская буква — это 2 байта.
export const MAX_PASSWORD_BYTES = 72
export const MAX_DISPLAY_NAME_LENGTH = 50

export function passwordProblem(password: string): string | null {
  if (password.length < MIN_PASSWORD_LENGTH) return `Пароль — не короче ${MIN_PASSWORD_LENGTH} символов`
  if (new TextEncoder().encode(password).length > MAX_PASSWORD_BYTES) {
    return `Пароль слишком длинный: не больше ${MAX_PASSWORD_BYTES} латинских символов или ${MAX_PASSWORD_BYTES / 2} русских букв`
  }
  return null
}

export type RegisterField = 'email' | 'displayName' | 'password' | 'consent' | 'form'

// У какого поля показать ошибку сервера. Коды и тексты — из ручки регистрации:
// 409 — почта занята, 422 — что-то не так с одним из полей, о нём сказано в тексте.
export function fieldOfError(error: unknown): RegisterField {
  if (!(error instanceof ApiError)) return 'form'
  if (error.status === 409) return 'email'
  if (error.status !== 422) return 'form'
  const detail = error.detail.toLowerCase()
  if (detail.includes('почт')) return 'email'
  if (detail.includes('имя')) return 'displayName'
  if (detail.includes('пароль')) return 'password'
  if (detail.includes('согласие')) return 'consent'
  return 'form'
}

export function errorText(error: unknown): string {
  return error instanceof ApiError ? error.detail : 'Не получилось. Проверьте связь и попробуйте ещё раз.'
}
