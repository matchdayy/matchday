import { useMemo, useState } from 'react'
import type { FantasyPlayer, FantasyRules } from '../../api/types'
import { Button, EmptyState } from '../ui'
import { PlayerRow } from './PlayerRow'
import { blockReason, type SquadState } from './squad'

type Sort = 'price-desc' | 'price-asc'

type Props = {
  players: FantasyPlayer[]
  selectedIds: Set<number>
  state: SquadState
  rules: FantasyRules
  onAdd: (player: FantasyPlayer) => void
}

// Список игроков турнира с фильтром по команде и сортировкой по стоимости.
// Уже выбранные сюда не попадают — они в блоке «Мой состав» сверху.
export function PlayerPicker({ players, selectedIds, state, rules, onAdd }: Props) {
  const [teamId, setTeamId] = useState<number | 'all'>('all')
  const [sort, setSort] = useState<Sort>('price-desc')

  const teams = useMemo(() => {
    const byId = new Map(players.map((player) => [player.team.id, player.team]))
    return [...byId.values()].sort((a, b) => a.name.localeCompare(b.name, 'ru'))
  }, [players])

  const full = state.count >= rules.squad_size
  const visible = players
    .filter((player) => !selectedIds.has(player.id) && (teamId === 'all' || player.team.id === teamId))
    .sort((a, b) => (sort === 'price-desc' ? b.price - a.price : a.price - b.price) || a.full_name.localeCompare(b.full_name, 'ru'))

  return (
    <section className="section" aria-labelledby="squad-picker-title">
      <h2 id="squad-picker-title">Игроки турнира</h2>
      <div className="squad-filters">
        <label className="squad-filters__item">
          <span className="text-small text-muted">Команда</span>
          <select
            className="input"
            value={teamId}
            onChange={(e) => setTeamId(e.target.value === 'all' ? 'all' : Number(e.target.value))}
          >
            <option value="all">Все команды</option>
            {teams.map((team) => (
              <option key={team.id} value={team.id}>
                {team.name}
              </option>
            ))}
          </select>
        </label>
        <label className="squad-filters__item">
          <span className="text-small text-muted">Сортировка</span>
          <select className="input" value={sort} onChange={(e) => setSort(e.target.value as Sort)}>
            <option value="price-desc">Сначала дорогие</option>
            <option value="price-asc">Сначала недорогие</option>
          </select>
        </label>
      </div>

      {full && (
        <p className="squad-note" id="squad-full-note">
          Состав полный. Чтобы взять другого игрока, сначала уберите кого-нибудь из состава.
        </p>
      )}
      {visible.length === 0 ? (
        <EmptyState>Игроков по этому фильтру нет.</EmptyState>
      ) : (
        <ul className="squad-list card card--flush">
          {visible.map((player) => {
            // Когда состав полный, причина одна для всех — она написана над списком, а не в каждой строке.
            const reason = full ? null : blockReason(player, state, rules)
            return (
              <PlayerRow
                key={player.id}
                player={player}
                reason={reason}
                renderAction={(describedBy) => (
                  <Button
                    className="squad-player__action"
                    disabled={full || reason !== null}
                    aria-describedby={full ? 'squad-full-note' : describedBy}
                    aria-label={`Добавить: ${player.full_name}`}
                    onClick={() => onAdd(player)}
                  >
                    Добавить
                  </Button>
                )}
              />
            )
          })}
        </ul>
      )}
    </section>
  )
}
