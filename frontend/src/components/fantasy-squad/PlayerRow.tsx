import { useId, type ReactNode } from 'react'
import type { FantasyPlayer } from '../../api/types'
import { positionLabel } from './labels'

type Props = {
  player: FantasyPlayer
  // Кнопка справа: «Добавить» или «Убрать». Нет — строка только для просмотра.
  action?: ReactNode
  // Почему «Добавить» неактивна — короткая строка под игроком
  reason?: string | null
  // Передаётся кнопке через aria-describedby, чтобы причина читалась вместе с ней
  renderAction?: (describedBy: string | undefined) => ReactNode
}

// Строка игрока: имя, «№9 · команда · позиция», стоимость и кнопка.
export function PlayerRow({ player, action, reason, renderAction }: Props) {
  const reasonId = useId()
  const meta = [player.number !== null ? `№${player.number}` : null, player.team.name, positionLabel(player.position)]
    .filter(Boolean)
    .join(' · ')

  return (
    <li className="squad-player">
      <div className="squad-player__body">
        <p className="squad-player__name">{player.full_name}</p>
        <p className="squad-player__meta">{meta}</p>
      </div>
      <p className="squad-player__price" aria-label={`Стоимость ${player.price}`}>
        {player.price}
      </p>
      {renderAction ? renderAction(reason ? reasonId : undefined) : action}
      {reason && (
        <p id={reasonId} className="squad-player__reason">
          {reason}
        </p>
      )}
    </li>
  )
}
