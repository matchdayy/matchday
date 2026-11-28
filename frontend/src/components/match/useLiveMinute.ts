import { useEffect, useState } from 'react'
import type { MatchClock } from '../../api/types'

// Как на бэкенде (services/match_clock.py): табло не уходит дальше 150-й минуты.
const MAX_MINUTE = 150

// Минута для табло. Игровое время считает сервер, а опрос идёт раз в 3 секунды —
// между ответами минута могла бы «застрять». Пока clock.running, досчитываем
// секунды, прошедшие с получения ответа (receivedAt — dataUpdatedAt из useMatch).
// На паузе и после матча показываем ровно то, что прислал сервер.
export function useLiveMinute(clock: MatchClock | null, receivedAt: number): number | null {
  const running = clock?.running ?? false
  const [now, setNow] = useState(() => Date.now())

  useEffect(() => {
    if (!running) return
    setNow(Date.now())
    const timer = window.setInterval(() => setNow(Date.now()), 1000)
    return () => window.clearInterval(timer)
  }, [running])

  if (!clock) return null
  if (!clock.running) return clock.minute

  const sinceResponse = Math.max(0, Math.floor((now - receivedAt) / 1000))
  const minute = Math.floor((clock.elapsed_seconds + sinceResponse) / 60) + 1
  // Назад от серверной минуты не откатываемся, даже если часы телефона спешат или отстают.
  return Math.min(Math.max(minute, clock.minute), MAX_MINUTE)
}
