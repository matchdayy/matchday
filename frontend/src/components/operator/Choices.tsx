// Крупные кнопки выбора для шагов мастера: команда и игрок.
// Выбранная кнопка залита зелёным — так при исправлении события видно, что было выбрано.

import type { Match, PlayerShort } from '../../api/types'
import { cx } from '../ui'
import { splitName } from './matchHelpers'

type TeamChoicesProps = {
  match: Match
  selectedId: number | null
  onSelect: (teamId: number) => void
}

export function TeamChoices({ match, selectedId, onSelect }: TeamChoicesProps) {
  return (
    <ul className="op-choices op-choices--wide">
      {[match.home_team, match.away_team].map((team) => (
        <li key={team.id}>
          <button
            type="button"
            className="op-choice op-choice--team"
            aria-pressed={team.id === selectedId}
            onClick={() => onSelect(team.id)}
          >
            {team.name}
          </button>
        </li>
      ))}
    </ul>
  )
}

type PlayerChoicesProps = {
  players: PlayerShort[]
  selectedId: number | null | undefined
  onSelect: (playerId: number) => void
  className?: string
}

export function PlayerChoices({ players, selectedId, onSelect, className }: PlayerChoicesProps) {
  if (players.length === 0) {
    return <p className="text-muted">В составе команды нет игроков. Добавить их может администратор.</p>
  }
  return (
    <ul className={cx('op-choices', className)}>
      {players.map((player) => {
        const { surname, firstName } = splitName(player.full_name)
        return (
          <li key={player.id}>
            <button
              type="button"
              className="op-choice"
              aria-pressed={player.id === selectedId}
              aria-label={player.number === null ? player.full_name : `№${player.number} ${player.full_name}`}
              onClick={() => onSelect(player.id)}
            >
              <span className="op-choice__number">{player.number ?? '—'}</span>
              <span className="op-choice__name">{surname}</span>
              {firstName && <span className="op-choice__first-name">{firstName}</span>}
            </button>
          </li>
        )
      })}
    </ul>
  )
}
