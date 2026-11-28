import { useEffect, useState } from 'react'
import { Button } from '../ui'
import './offline.css'

type Props = {
  // Сколько событий ещё не дошло до сервера
  pendingCount: number
  // Последняя попытка отправить не дошла до сервера
  offline: boolean
  sending: boolean
  onFlush: () => void
  // Сервер отклонил событие из очереди (4xx) — показываем его текст
  error: string | null
  onDismissError: () => void
}

// Браузер сам говорит, есть ли сеть: событие offline приходит сразу,
// не дожидаясь неудачного запроса.
function useBrowserOnline(): boolean {
  const [online, setOnline] = useState(() => navigator.onLine)
  useEffect(() => {
    const update = () => setOnline(navigator.onLine)
    window.addEventListener('online', update)
    window.addEventListener('offline', update)
    return () => {
      window.removeEventListener('online', update)
      window.removeEventListener('offline', update)
    }
  }, [])
  return online
}

// Плашка офлайн-очереди: «Нет подключения», «Не отправлено: 2» и «Отправить сейчас».
// Пока очередь пуста и связь есть, плашки нет.
export function OfflineBanner({ pendingCount, offline, sending, onFlush, error, onDismissError }: Props) {
  const browserOnline = useBrowserOnline()
  const noConnection = !browserOnline || offline

  return (
    <>
      {error && (
        <div className="offline-banner offline-banner--error" role="alert">
          <p className="offline-banner__title">Событие не сохранилось</p>
          <p>{error}</p>
          <Button onClick={onDismissError}>Понятно</Button>
        </div>
      )}
      {(pendingCount > 0 || noConnection) && (
        <div className={pendingCount > 0 ? 'offline-banner' : 'offline-banner offline-banner--compact'} role="status">
          <p className="offline-banner__title">{noConnection ? 'Нет подключения' : 'Отправляем события'}</p>
          {pendingCount > 0 ? (
            <>
              <p className="offline-banner__count">Не отправлено: {pendingCount}</p>
              <p className="offline-banner__text">
                События сохранены на телефоне и уйдут сами, как только появится связь. Счёт обновится после
                отправки.
              </p>
              <Button block onClick={onFlush} disabled={sending}>
                {sending ? 'Отправляем…' : 'Отправить сейчас'}
              </Button>
            </>
          ) : (
            <p className="offline-banner__text">Новые события сохранятся на телефоне и уйдут позже.</p>
          )}
        </div>
      )}
    </>
  )
}
