import { useState } from 'react'
import type { Match, MatchEvent } from '../../api/types'
import { Button } from '../ui'
import { PlayerChoices, TeamChoices } from './Choices'
import { MinuteInput } from './MinuteInput'
import { WizardFrame } from './WizardFrame'
import { findPlayer, opponentId, playerLabel, playersOf, teamOf, type EventInput } from './matchHelpers'

type Props = {
  match: Match
  // Задано — исправляем это событие: шаги те же, значения подставлены
  event?: MatchEvent
  defaultMinute: number
  saving?: boolean
  error?: Error | null
  onSave: (input: EventInput) => void
  onCancel: () => void
}

type Step = 1 | 2 | 3

type State = {
  // Команда, которой засчитан гол. У автогола забивает игрок соперника.
  teamId: number | null
  ownGoal: boolean
  playerId: number | null
  // undefined — ещё не выбрано, null — «Без передачи»
  assistId: number | null | undefined
  minute: number
}

function initialState(match: Match, event: MatchEvent | undefined, defaultMinute: number): State {
  if (!event) return { teamId: null, ownGoal: false, playerId: null, assistId: undefined, minute: defaultMinute }
  return {
    // team_id события — команда игрока, а не та, кому засчитан гол
    teamId: event.is_own_goal ? opponentId(match, event.team_id) : event.team_id,
    ownGoal: event.is_own_goal,
    playerId: event.player.id,
    assistId: event.assist?.id ?? null,
    minute: event.minute,
  }
}

// Гол в три шага: команда → кто забил (или «Автогол») → ассистент и минута.
export function GoalWizard({ match, event, defaultMinute, saving, error, onSave, onCancel }: Props) {
  const [state, setState] = useState(() => initialState(match, event, defaultMinute))
  // Исправление начинается с последнего шага: чаще всего правят минуту или ассистента
  const [step, setStep] = useState<Step>(event ? 3 : 1)
  const update = (patch: Partial<State>) => setState((s) => ({ ...s, ...patch }))

  if (step === 1 || state.teamId === null) {
    return (
      <WizardFrame editing={Boolean(event)} step={1} steps={3} title="Гол — какой команде?" onBack={onCancel}>
        <TeamChoices
          match={match}
          selectedId={state.teamId}
          onSelect={(teamId) => {
            // Другая команда — прежний выбор игроков к ней не относится
            if (teamId !== state.teamId) update({ teamId, ownGoal: false, playerId: null, assistId: undefined })
            setStep(2)
          }}
        />
      </WizardFrame>
    )
  }

  const team = teamOf(match, state.teamId)
  const scorerTeamId = state.ownGoal ? opponentId(match, state.teamId) : state.teamId

  if (step === 2 || state.playerId === null) {
    return (
      <WizardFrame
        editing={Boolean(event)}
        step={2}
        steps={3}
        title={state.ownGoal ? 'Кто забил в свои ворота?' : 'Кто забил?'}
        onBack={() => setStep(1)}
      >
        <p className="op-step__summary">Гол засчитан: {team.name}</p>
        <button
          type="button"
          className="op-toggle"
          aria-pressed={state.ownGoal}
          onClick={() => update({ ownGoal: !state.ownGoal, playerId: null, assistId: undefined })}
        >
          Автогол
          <span className="op-toggle__state">
            {state.ownGoal ? `игрок «${teamOf(match, scorerTeamId).name}»` : 'выключен'}
          </span>
        </button>
        <PlayerChoices
          players={playersOf(match, scorerTeamId)}
          selectedId={state.playerId}
          onSelect={(playerId) => {
            const keepAssist = playerId === state.playerId && !state.ownGoal
            update({ playerId, assistId: keepAssist ? state.assistId : state.ownGoal ? null : undefined })
            setStep(3)
          }}
        />
      </WizardFrame>
    )
  }

  const scorer = findPlayer(match, state.playerId)
  const assistChosen = state.ownGoal || state.assistId !== undefined
  const save = () =>
    onSave({
      type: 'goal',
      minute: state.minute,
      player_id: state.playerId!,
      assist_player_id: state.ownGoal ? null : (state.assistId ?? null),
      is_own_goal: state.ownGoal,
    })

  return (
    <WizardFrame editing={Boolean(event)}
      step={3}
      steps={3}
      title={state.ownGoal ? 'Минута автогола' : 'Кто отдал передачу?'}
      onBack={() => setStep(2)}
      save={{
        label: 'Сохранить',
        onClick: save,
        disabled: !assistChosen,
        hint: 'Выберите ассистента или «Без передачи»',
      }}
      saving={saving}
      error={error}
    >
      <p className="op-step__summary">
        {state.ownGoal ? `Автогол в пользу ${team.name}` : `Гол · ${team.name}`}
        {scorer && ` · ${playerLabel(scorer)}`}
        {state.ownGoal && ` (${teamOf(match, scorerTeamId).name})`}
      </p>
      <MinuteInput value={state.minute} onChange={(minute) => update({ minute })} />
      {!state.ownGoal && (
        <>
          <Button
            block
            variant={state.assistId === null ? 'primary' : 'secondary'}
            aria-pressed={state.assistId === null}
            onClick={() => update({ assistId: null })}
          >
            Без передачи
          </Button>
          <PlayerChoices
            players={playersOf(match, state.teamId).filter((p) => p.id !== state.playerId)}
            selectedId={state.assistId}
            onSelect={(assistId) => update({ assistId })}
          />
        </>
      )}
    </WizardFrame>
  )
}
