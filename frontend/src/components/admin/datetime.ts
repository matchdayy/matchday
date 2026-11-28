// Перевод между ISO-временем API и полем <input type="datetime-local">,
// которое показывает время в часовом поясе устройства и сам пояс не хранит.

const pad = (value: number) => String(value).padStart(2, '0')

// "2026-12-01T15:00:00Z" → "2026-12-01T18:00" на устройстве с московским временем
export function toLocalInput(iso: string | null | undefined): string {
  if (!iso) return ''
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return ''
  const day = `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
  return `${day}T${pad(date.getHours())}:${pad(date.getMinutes())}`
}

// Обратно — в ISO с поясом, чтобы сервер понял время однозначно.
export function fromLocalInput(value: string): string {
  return new Date(value).toISOString()
}

const dateTimeFormat = new Intl.DateTimeFormat('ru-RU', {
  day: 'numeric',
  month: 'long',
  year: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
})

const dateFormat = new Intl.DateTimeFormat('ru-RU', { day: 'numeric', month: 'long', year: 'numeric' })

// «1 декабря 2026 г. в 18:00»
export function formatDateTime(iso: string): string {
  return dateTimeFormat.format(new Date(iso))
}

// «1 декабря 2026 г.»
export function formatDate(iso: string): string {
  return dateFormat.format(new Date(iso))
}
