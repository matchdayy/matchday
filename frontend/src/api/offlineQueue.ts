// Офлайн-очередь событий оператора. У поля связь бывает плохой, а потерянный гол —
// это неправильный счёт, таблица и статистика. Поэтому новое событие сначала
// кладётся в localStorage и только потом отправляется; не дошло — повторим.
//
// Повторять безопасно: у каждого события свой client_id, и сервер на повтор
// отвечает уже созданным событием, второго не появится.

import { useCallback, useEffect, useRef, useSyncExternalStore } from 'react'
import { ApiError, apiSend, newClientId } from './client'
import { useInvalidateAfterMatchChange } from './hooks'
import type { MatchEvent, NewEvent } from './types'

// Повтор раз в 10 секунд, пока в очереди что-то есть, — на случай, если браузер
// не прислал событие online (так бывает, когда сеть есть, а сервер недоступен).
export const RETRY_INTERVAL_MS = 10_000

export type PendingEvent = NewEvent & {
  client_id: string
  // Когда оператор нажал «Сохранить»: по нему видно, сколько событие ждёт связи
  queued_at: string
}

export type EventQueue = {
  enqueue(event: NewEvent): void // client_id подставляется сам
  pending: PendingEvent[] // по порядку ввода
  flush(): Promise<void>
  lastError: string | null // текст сервера, если событие отклонено (4xx) и убрано из очереди
  dismissError(): void
  sending: boolean
  // Последняя попытка не дошла до сервера
  offline: boolean
}

type QueueState = { pending: PendingEvent[]; lastError: string | null; sending: boolean; offline: boolean }

const storageKey = (matchId: number) => `matchday.eventQueue.${matchId}`

// ---------- Хранилище ----------
// Состояние очереди живёт на уровне модуля, а не в компоненте: так две копии хука
// (или повторный монтаж экрана) не отправят одно событие одновременно.

const states = new Map<number, QueueState>()
const listeners = new Map<number, Set<() => void>>()
const flushes = new Map<number, Promise<void>>()

// localStorage оборачиваем в try/catch: в приватном режиме и при запрещённых cookie он бросает
// исключение. Тогда очередь живёт только в памяти — до перезагрузки страницы.
function readStorage(matchId: number): PendingEvent[] {
  try {
    const raw = localStorage.getItem(storageKey(matchId))
    const parsed: unknown = raw ? JSON.parse(raw) : []
    return Array.isArray(parsed) ? (parsed as PendingEvent[]) : []
  } catch {
    return []
  }
}

function writeStorage(matchId: number, pending: PendingEvent[]): void {
  try {
    if (pending.length === 0) localStorage.removeItem(storageKey(matchId))
    else localStorage.setItem(storageKey(matchId), JSON.stringify(pending))
  } catch {
    // Не записалось — событие всё равно в памяти и уйдёт, пока страница открыта.
  }
}

function getState(matchId: number): QueueState {
  let state = states.get(matchId)
  if (!state) {
    state = { pending: readStorage(matchId), lastError: null, sending: false, offline: false }
    states.set(matchId, state)
  }
  return state
}

// Новый объект на каждое изменение: useSyncExternalStore сравнивает снимки по ссылке.
function setState(matchId: number, patch: Partial<QueueState>): void {
  const next = { ...getState(matchId), ...patch }
  states.set(matchId, next)
  if (patch.pending) writeStorage(matchId, patch.pending)
  listeners.get(matchId)?.forEach((listener) => listener())
}

function subscribe(matchId: number, listener: () => void): () => void {
  const set = listeners.get(matchId) ?? new Set()
  set.add(listener)
  listeners.set(matchId, set)
  return () => set.delete(listener)
}

function removeFromQueue(matchId: number, clientId: string): void {
  setState(matchId, { pending: getState(matchId).pending.filter((e) => e.client_id !== clientId) })
}

// ---------- Отправка ----------

// Что делать с событием, которое не отправилось.
function isWorthRetrying(error: unknown): boolean {
  if (!(error instanceof ApiError)) return true
  // 0 — нет связи; 5xx — сервер прилёг; 401 — истёк вход: после повторного входа событие примут.
  // Остальные 4xx (матч завершён, игрок не из матча) повтором не лечатся.
  return error.status === 0 || error.status === 401 || error.status >= 500
}

// По одному и по порядку: второе событие не уходит, пока не дошло первое.
async function sendAll(matchId: number, onSent: () => Promise<unknown>): Promise<void> {
  if (getState(matchId).pending.length === 0) return
  setState(matchId, { sending: true })
  try {
    for (let next = getState(matchId).pending[0]; next; next = getState(matchId).pending[0]) {
      const { queued_at: _queuedAt, ...event } = next
      try {
        await apiSend<MatchEvent>('POST', `/api/matches/${matchId}/events`, event)
      } catch (error) {
        if (isWorthRetrying(error)) {
          setState(matchId, { offline: error instanceof ApiError && error.status === 0 })
          return
        }
        removeFromQueue(matchId, next.client_id)
        setState(matchId, { lastError: error instanceof ApiError ? error.detail : 'Событие не сохранилось' })
        continue
      }
      // Сначала перечитываем матч, потом убираем из очереди — иначе событие
      // на мгновение пропадёт из ленты: из очереди уже ушло, в ответе сервера ещё нет.
      await onSent()
      removeFromQueue(matchId, next.client_id)
      setState(matchId, { offline: false })
    }
  } finally {
    setState(matchId, { sending: false })
  }
}

function flushQueue(matchId: number, onSent: () => Promise<unknown>): Promise<void> {
  const running = flushes.get(matchId)
  if (running) return running
  const flush = sendAll(matchId, onSent).finally(() => flushes.delete(matchId))
  flushes.set(matchId, flush)
  return flush
}

// ---------- Хук ----------

// const queue = useEventQueue(matchId)
// queue.enqueue({ type: 'goal', player_id: 12, minute: 37 })
export function useEventQueue(matchId: number): EventQueue {
  const state = useSyncExternalStore(
    useCallback((listener: () => void) => subscribe(matchId, listener), [matchId]),
    () => getState(matchId),
  )

  // Как после useAddEvent: перечитываем матч, а с ним таблицу, бомбардиров и статистику.
  // Сама функция новая на каждом рендере, поэтому держим последнюю в ref.
  const invalidate = useInvalidateAfterMatchChange(matchId)
  const invalidateRef = useRef(invalidate)
  invalidateRef.current = invalidate
  const onSent = useCallback(() => invalidateRef.current(), [])

  const flush = useCallback(() => flushQueue(matchId, onSent), [matchId, onSent])

  const enqueue = useCallback(
    (event: NewEvent) => {
      const queued: PendingEvent = { ...event, client_id: newClientId(), queued_at: new Date().toISOString() }
      setState(matchId, { pending: [...getState(matchId).pending, queued] })
      void flush()
    },
    [matchId, flush],
  )

  const dismissError = useCallback(() => setState(matchId, { lastError: null }), [matchId])

  const hasPending = state.pending.length > 0

  // После перезагрузки страницы в очереди могут остаться события — отправляем сразу.
  useEffect(() => {
    void flush()
  }, [flush])

  useEffect(() => {
    const onOnline = () => void flush()
    window.addEventListener('online', onOnline)
    return () => window.removeEventListener('online', onOnline)
  }, [flush])

  useEffect(() => {
    if (!hasPending) return
    const timer = window.setInterval(() => void flush(), RETRY_INTERVAL_MS)
    return () => window.clearInterval(timer)
  }, [hasPending, flush])

  return {
    enqueue,
    pending: state.pending,
    flush,
    lastError: state.lastError,
    dismissError,
    sending: state.sending,
    offline: state.offline,
  }
}
