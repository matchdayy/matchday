import { useState } from 'react'
import { ApiError } from '../../api/client'
import { useSaveLineup } from '../../api/hooks'
import type { FantasyPlayer, FantasyRules, Lineup, Round } from '../../api/types'
import { Button, EmptyState } from '../ui'
import { formatDeadline } from './labels'
import { PlayerPicker } from './PlayerPicker'
import { PlayerRow } from './PlayerRow'
import { SquadCounters } from './SquadCounters'
import { squadProblems, squadState } from './squad'

type Props = {
  round: Round
  rules: FantasyRules
  players: FantasyPlayer[]
  // Сохранённый состав на этот тур; null — ещё не присылали
  lineup: Lineup | null
  // Состав прошлого тура — его можно взять за основу, если на этот тур состава ещё нет
  previous?: { title: string; lineup: Lineup } | null
}

function sameIds(a: number[], b: number[]): boolean {
  return a.length === b.length && [...a].sort().join() === [...b].sort().join()
}

// Сбор состава на один тур. Черновик живёт здесь, на сервер уходит по «Сохранить состав».
// Страница монтирует его с key={round.id}: при смене тура черновик начинается заново.
export function SquadBuilder({ round, rules, players, lineup, previous }: Props) {
  const savedIds = lineup?.players.map((player) => player.id) ?? []
  const [draftIds, setDraftIds] = useState<number[]>(savedIds)
  const save = useSaveLineup(round.id)

  // Сервер отвечает locked, но состава может ещё не быть — тогда смотрим на дедлайн и закрытие тура.
  const locked = lineup?.locked ?? (round.closed_at !== null || Date.now() >= Date.parse(round.deadline))

  if (locked) return <LockedSquad round={round} lineup={lineup} rules={rules} />

  const byId = new Map([...(lineup?.players ?? []), ...players].map((player) => [player.id, player]))
  const selected = draftIds.flatMap((id) => byId.get(id) ?? [])
  const state = squadState(selected)
  const problems = squadProblems(state, rules)
  const dirty = !sameIds(draftIds, savedIds)

  const add = (player: FantasyPlayer) => {
    save.reset()
    setDraftIds((ids) => [...ids, player.id])
  }
  const remove = (player: FantasyPlayer) => {
    save.reset()
    setDraftIds((ids) => ids.filter((id) => id !== player.id))
  }
  const submit = () => save.mutate(draftIds)

  return (
    <>
      <div className="card squad-summary">
        <p className="squad-summary__round">{round.title}</p>
        <p className="text-muted">Состав можно менять до {formatDeadline(round.deadline)}</p>
        <SquadCounters state={state} rules={rules} />
      </div>

      <section className="section" aria-labelledby="squad-selected-title">
        <h2 id="squad-selected-title">Мой состав</h2>
        {previous && !lineup && draftIds.length === 0 && (
          <div className="squad-copy">
            <p className="text-muted text-small">На этот тур состава ещё нет.</p>
            <Button block onClick={() => setDraftIds(previous.lineup.players.map((player) => player.id))}>
              Взять состав прошлого тура ({previous.title})
            </Button>
          </div>
        )}
        <ul className="squad-list card card--flush">
          {selected.map((player) => (
            <PlayerRow
              key={player.id}
              player={player}
              action={
                <Button
                  className="squad-player__action"
                  aria-label={`Убрать: ${player.full_name}`}
                  onClick={() => remove(player)}
                >
                  Убрать
                </Button>
              }
            />
          ))}
          {Array.from({ length: Math.max(0, rules.squad_size - selected.length) }, (_, index) => (
            <li key={`empty-${index}`} className="squad-player squad-player--empty">
              Свободное место
            </li>
          ))}
        </ul>

        <div className="squad-save">
          {problems.length > 0 && (
            <ul className="squad-note">
              {problems.map((problem) => (
                <li key={problem}>{problem}</li>
              ))}
            </ul>
          )}
          {save.isError && (
            <p className="state state--error" role="alert">
              {save.error instanceof ApiError ? save.error.detail : 'Не удалось сохранить. Попробуйте ещё раз.'}
            </p>
          )}
          {!dirty && lineup && !save.isError && (
            <p className="squad-saved" role="status">
              Состав сохранён
            </p>
          )}
          {dirty && problems.length === 0 && !save.isError && (
            <p className="text-muted text-small">Есть несохранённые изменения.</p>
          )}
          <Button variant="primary" block disabled={!dirty || problems.length > 0 || save.isPending} onClick={submit}>
            {save.isPending ? 'Сохраняем…' : 'Сохранить состав'}
          </Button>
        </div>
      </section>

      <PlayerPicker
        players={players}
        selectedIds={new Set(draftIds)}
        state={state}
        rules={rules}
        onAdd={add}
      />
    </>
  )
}

// После дедлайна или закрытия тура — только просмотр.
function LockedSquad({ round, lineup, rules }: { round: Round; lineup: Lineup | null; rules: FantasyRules }) {
  return (
    <>
      <div className="card squad-summary squad-summary--locked">
        <p className="squad-summary__round">{round.title}</p>
        <p className="squad-closed">Приём составов закрыт</p>
        <p className="text-muted text-small">
          {round.closed_at ? 'Тур закрыт, очки начислены.' : 'Дедлайн прошёл, очки начислят после закрытия тура.'}
        </p>
        {lineup && <SquadCounters state={squadState(lineup.players)} rules={rules} />}
      </div>
      <section className="section" aria-labelledby="squad-locked-title">
        <h2 id="squad-locked-title">Мой состав</h2>
        {lineup ? (
          <ul className="squad-list card card--flush">
            {lineup.players.map((player) => (
              <PlayerRow key={player.id} player={player} />
            ))}
          </ul>
        ) : (
          <EmptyState>
            На этот тур состав не присылали. Если в прошлых турах состав был, засчитается последний из них.
          </EmptyState>
        )}
      </section>
    </>
  )
}
