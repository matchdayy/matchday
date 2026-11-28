import type { ReactNode } from 'react'

type Props = {
  // Короткая фраза по UI-kit: «Матчей пока нет.»
  children: ReactNode
  // Кнопка или ссылка под текстом, если пользователю есть что сделать
  action?: ReactNode
}

export function EmptyState({ children, action }: Props) {
  return (
    <div className="state state--empty">
      <p>{children}</p>
      {action}
    </div>
  )
}
