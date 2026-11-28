import { useEffect, useState } from 'react'
import type { MatchClock } from '../../api/types'
import { MAX_MINUTE } from './matchHelpers'

export type GameClock = {
  elapsedSeconds: number
  minute: number
  running: boolean
  // «41:07» — минуты и секунды игрового времени
  text: string
}

// Игровое время между опросами сервера. Сервер отдаёт clock раз в 3 секунды, а без связи
// не отдаёт вовсе — пока clock.running, досчитываем секунды от момента ответа сами.
// Паузы сервер уже вычел, на паузе часы стоят.
export function useGameClock(clock: MatchClock | null, receivedAt: number): GameClock | null {
  const [now, setNow] = useState(() => Date.now())
  const running = clock?.running ?? false

  useEffect(() => {
    if (!running) return
    setNow(Date.now())
    const timer = window.setInterval(() => setNow(Date.now()), 1000)
    return () => window.clearInterval(timer)
  }, [running])

  if (!clock) return null
  const sinceResponse = running ? Math.max(0, Math.floor((now - receivedAt) / 1000)) : 0
  const elapsedSeconds = clock.elapsed_seconds + sinceResponse
  // Та же формула, что у сервера: minute = elapsed_seconds // 60 + 1, не больше 150.
  // Сразу после ответа она совпадает с clock.minute.
  const minute = running ? Math.min(Math.floor(elapsedSeconds / 60) + 1, MAX_MINUTE) : clock.minute
  const minutes = Math.floor(elapsedSeconds / 60)
  const seconds = elapsedSeconds % 60
  return {
    elapsedSeconds,
    minute,
    running,
    text: `${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`,
  }
}
