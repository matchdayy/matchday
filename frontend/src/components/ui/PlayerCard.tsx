import type { PlayerShort, TeamShort } from '../../api/types'
import { Card } from './Card'

type Props = {
  player: PlayerShort
  // Команду не передают там, где она и так понятна, — например, в составе на странице команды
  team?: TeamShort
  // Цифра справа, например голы в списке бомбардиров
  value?: number
  valueLabel?: string
  // false — карточка не ведёт на страницу игрока
  link?: boolean
}

// Карточка игрока из UI-kit: имя, ниже «позиция · команда · номер».
export function PlayerCard({ player, team, value, valueLabel, link = true }: Props) {
  const meta = [player.position, team?.name, player.number !== null ? `№${player.number}` : null]
    .filter(Boolean)
    .join(' · ')

  return (
    <Card to={link ? `/players/${player.id}` : undefined} flush>
      <div className="player-card">
        <div className="player-card__body">
          <p className="player-card__name">{player.full_name}</p>
          {meta && <p className="player-card__meta">{meta}</p>}
        </div>
        {value !== undefined && (
          <p className="player-card__value">
            {value}
            {valueLabel && <span className="player-card__value-label">{valueLabel}</span>}
          </p>
        )}
      </div>
    </Card>
  )
}
