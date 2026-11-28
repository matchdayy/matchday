import { useState, type FormEvent } from 'react'
import type { Match, PlayerShort, TeamShort } from '../../api/types'
import { Button, cx } from '../ui'

type Props = {
  match: Match
  pending: boolean
  onVote: (playerId: number) => void
  // Выбрали другого игрока — старая ошибка сервера уже не про него
  onChange: () => void
}

// Выбор лучшего игрока: игроки обеих команд крупными кнопками и «Проголосовать».
// Кнопки — это радиокнопки: выбрать можно одного, клавиатурой тоже работает.
export function VotePicker({ match, pending, onVote, onChange }: Props) {
  const [selected, setSelected] = useState<number | null>(null)

  if (match.home_players.length === 0 && match.away_players.length === 0) {
    return <p className="text-muted">Составы команд не заявлены — голосовать пока не за кого.</p>
  }

  const submit = (event: FormEvent) => {
    event.preventDefault()
    if (selected !== null) onVote(selected)
  }
  const choose = (playerId: number) => {
    setSelected(playerId)
    onChange()
  }

  return (
    <form className="stack" onSubmit={submit}>
      <TeamOptions team={match.home_team} players={match.home_players} selected={selected} onChoose={choose} />
      <TeamOptions team={match.away_team} players={match.away_players} selected={selected} onChoose={choose} />
      <Button type="submit" variant="primary" block disabled={selected === null || pending}>
        {pending ? 'Отправляем…' : 'Проголосовать'}
      </Button>
    </form>
  )
}

type TeamOptionsProps = {
  team: TeamShort
  players: PlayerShort[]
  selected: number | null
  onChoose: (playerId: number) => void
}

function TeamOptions({ team, players, selected, onChoose }: TeamOptionsProps) {
  if (players.length === 0) return null
  return (
    <fieldset className="vote-team">
      <legend className="vote-team__name">{team.name}</legend>
      <div className="vote-options">
        {players.map((player) => {
          const meta = [player.number !== null ? `№${player.number}` : null, player.position].filter(Boolean).join(' · ')
          return (
            <label key={player.id} className={cx('vote-option', selected === player.id && 'vote-option--selected')}>
              <input
                type="radio"
                name="best-player"
                value={player.id}
                checked={selected === player.id}
                onChange={() => onChoose(player.id)}
              />
              <span className="vote-option__body">
                <span className="vote-option__name">{player.full_name}</span>
                {meta && <span className="vote-option__meta">{meta}</span>}
              </span>
            </label>
          )
        })}
      </div>
    </fieldset>
  )
}
