import { ApiError } from '../../api/client'

// Ошибку сервера показываем как есть: тексты 409 и 422 на бэкенде уже написаны для человека.
export function FormError({ error }: { error: Error | null }) {
  if (!error) return null
  const text = error instanceof ApiError ? error.detail : 'Не удалось сохранить. Попробуйте ещё раз.'
  return (
    <p className="form-error" role="alert">
      {text}
    </p>
  )
}
