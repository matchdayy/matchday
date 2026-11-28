import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { cx } from './cx'

type Props = {
  children: ReactNode
  // Задан — вся карточка становится ссылкой на этот адрес
  to?: string
  // live — оранжевая полоса слева, как у идущего матча
  accent?: 'live'
  // flush — без внутренних отступов: для таблиц и списков, которые сами задают отступы
  flush?: boolean
  className?: string
}

export function Card({ children, to, accent, flush = false, className }: Props) {
  const classes = cx('card', to && 'card--link', accent === 'live' && 'card--live', flush && 'card--flush', className)

  if (to) {
    return (
      <Link to={to} className={classes}>
        {children}
      </Link>
    )
  }
  return <div className={classes}>{children}</div>
}
