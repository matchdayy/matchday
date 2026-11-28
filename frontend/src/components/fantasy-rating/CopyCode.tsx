import { useEffect, useRef, useState } from 'react'
import { Button } from '../ui'

// navigator.clipboard есть только на https и localhost. Телефон в локальной сети открывает
// приложение по http — тогда копируем по-старому, через выделение текста.
async function copyText(text: string): Promise<boolean> {
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text)
      return true
    }
  } catch {
    // Браузер не разрешил — пробуем запасной способ ниже.
  }
  const field = document.createElement('textarea')
  field.value = text
  field.setAttribute('readonly', '')
  field.style.position = 'absolute'
  field.style.left = '-9999px'
  document.body.appendChild(field)
  field.select()
  let copied = false
  try {
    copied = document.execCommand('copy')
  } catch {
    copied = false
  }
  field.remove()
  return copied
}

// Код приглашения в лигу крупно и кнопка «Скопировать».
export function CopyCode({ code }: { code: string }) {
  const [status, setStatus] = useState<'idle' | 'copied' | 'failed'>('idle')
  const timer = useRef<number | undefined>(undefined)

  useEffect(() => () => window.clearTimeout(timer.current), [])

  const copy = async () => {
    setStatus((await copyText(code)) ? 'copied' : 'failed')
    window.clearTimeout(timer.current)
    timer.current = window.setTimeout(() => setStatus('idle'), 2500)
  }

  return (
    <div className="invite-code">
      <p className="text-small text-muted">Код приглашения</p>
      <div className="invite-code__row">
        <code className="invite-code__value">{code}</code>
        <Button onClick={copy}>Скопировать</Button>
      </div>
      <p className="text-small text-muted" role="status">
        {status === 'copied' && 'Скопировано — отправьте код друзьям.'}
        {status === 'failed' && 'Не получилось скопировать — выделите код и скопируйте вручную.'}
        {status === 'idle' && 'Друзья вводят его на странице рейтинга в блоке «Мои лиги».'}
      </p>
    </div>
  )
}
