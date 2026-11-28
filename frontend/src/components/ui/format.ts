// Даты и время для экранов — только через Intl, без сторонних библиотек.

// Даты турнира приходят как "2026-11-10" без часового пояса. Читаем их как полночь UTC
// и форматируем тоже в UTC — иначе западнее Гринвича день съехал бы на вчерашний.
function parseDay(day: string): Date {
  return new Date(`${day}T00:00:00Z`)
}

const dayFormat = new Intl.DateTimeFormat('ru-RU', { day: 'numeric', month: 'long', timeZone: 'UTC' })
const yearFormat = new Intl.DateTimeFormat('ru-RU', { year: 'numeric', timeZone: 'UTC' })

// «10 ноя»: Intl в коротком виде даёт «нояб.» и «сент.», а в макетах везде три буквы.
// Берём полное название в родительном падеже и обрезаем — «мая», «июн», «сен».
function shortDay(date: Date, format: Intl.DateTimeFormat = dayFormat): string {
  const parts = format.formatToParts(date)
  const day = parts.find((part) => part.type === 'day')?.value ?? ''
  const month = parts.find((part) => part.type === 'month')?.value ?? ''
  return `${day} ${month.slice(0, 3)}`
}

// «10 ноя — 15 дек 2026»; если турнир переходит через Новый год — год у обеих дат.
export function formatDateRange(start: string, end: string): string {
  const startDate = parseDay(start)
  const endDate = parseDay(end)
  const startYear = yearFormat.format(startDate)
  const endYear = yearFormat.format(endDate)
  const from = startYear === endYear ? shortDay(startDate) : `${shortDay(startDate)} ${startYear}`
  return `${from} — ${shortDay(endDate)} ${endYear}`
}

// Вид спорта приходит кодом ("football"). Незнакомый код показываем как есть,
// чтобы новый вид спорта в базе не сломал экран.
const SPORT_LABELS: Record<string, string> = {
  football: 'Футбол',
  futsal: 'Мини-футбол',
  basketball: 'Баскетбол',
  volleyball: 'Волейбол',
  hockey: 'Хоккей',
}

export function formatSport(sport: string): string {
  return SPORT_LABELS[sport] ?? sport
}

// Время матча показываем в часовом поясе зрителя.
const localDayFormat = new Intl.DateTimeFormat('ru-RU', { day: 'numeric', month: 'long' })
const timeFormat = new Intl.DateTimeFormat('ru-RU', { hour: '2-digit', minute: '2-digit' })

// «18:00»
export function formatMatchTime(iso: string): string {
  return timeFormat.format(new Date(iso))
}

// «1 дек»
export function formatMatchDay(iso: string): string {
  return shortDay(new Date(iso), localDayFormat)
}

// «1 дек, 18:00»
export function formatMatchDate(iso: string): string {
  const date = new Date(iso)
  return `${shortDay(date, localDayFormat)}, ${timeFormat.format(date)}`
}

// Форма слова после числа: plural(1, ['гол', 'гола', 'голов']) — «гол», 3 — «гола», 11 — «голов».
export function plural(count: number, [one, few, many]: [string, string, string]): string {
  const mod10 = count % 10
  const mod100 = count % 100
  if (mod10 === 1 && mod100 !== 11) return one
  if (mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14)) return few
  return many
}
