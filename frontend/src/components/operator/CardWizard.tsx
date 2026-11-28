import { useState } from 'react'
import type { Match, MatchEvent } from '../../api/types'
import { PlayerChoices, TeamChoices } from './Choices'
import { MinuteInput } from './MinuteInput'
import { WizardFrame } from './WizardFrame'
import { findPlayer, playerLabel, playersOf, teamOf, type EventInput } from './matchHelpers'

type CardType = 'yellow_card' | 'red_card'

const CARD_TYPES: CardType[] = ['yellow_card', 'red_card']

type Props = {
  match: Match
  // Задано — исправляем эту карточку: шаги те же, значения подставлены
  event?: MatchEvent
  defaultMinute: number
  saving?: boolean
  error?: Error | null
  onSave: (input: EventInput) => void
  onCancel: () => void
}

type Step = 1 | 2 | 3

type State = { teamId: number | null; playerId: number | null; cardType: CardType | null; minute: number }

function initialState(event: MatchEvent | undefined, defaultMinute: number): State {
  if (!event || event.type === 'goal') return { teamId: null, playerId: null, cardType: null, minute: defaultMinute }
  return { teamId: event.team_id, playerId: event.player.id, cardType: event.type, minute: event.minute }
}

// Карточка в три шага: команда → игрок → жёлтая или красная и минута.
export function CardWizard({ match, event, defaultMinute, saving, error, onSave, onCancel }: Props) {
  const [state, setState] = useState(() => initialState(event, defaultMinute))
  const [step, setStep] = useState<Step>(event ? 3 : 1)
  const update = (patch: Partial<State>) => setState((s) => ({ ...s, ...patch }))

  if (step === 1 || state.teamId === null) {
    return (
      <WizardFrame editing={Boolean(event)} step={1} steps={3} title="Карточка — какой команде?" onBack={onCancel}>
        <TeamChoices
          match={match}
          selectedId={state.teamId}
          onSelect={(teamId) => {
            if (teamId !== state.teamId) update({ teamId, playerId: null })
            setStep(2)
          }}
        />
      </WizardFrame>
    )
  }

  const team = teamOf(match, state.teamId)

  if (step === 2 || state.playerId === null) {
    return (
      <WizardFrame editing={Boolean(event)} step={2} steps={3} title="Кому карточка?" onBack={() => setStep(1)}>
        <p className="op-step__summary">Команда: {team.name}</p>
        <PlayerChoices
          players={playersOf(match, state.teamId)}
          selectedId={state.playerId}
          onSelect={(playerId) => {
            update({ playerId })
            setStep(3)
          }}
        />
      </WizardFrame>
    )
  }

  const player = findPlayer(match, state.playerId)
  const save = () =>
    state.cardType &&
    onSave({
      type: state.cardType,
      minute: state.minute,
      player_id: state.playerId!,
      assist_player_id: null,
      is_own_goal: false,
    })

  return (
    <WizardFrame editing={Boolean(event)}
      step={3}
      steps={3}
      title="Какая карточка?"
      onBack={() => setStep(2)}
      save={{
        label: 'Сохранить',
        onClick: save,
        disabled: state.cardType === null,
        hint: 'Выберите жёлтую или красную',
      }}
      saving={saving}
      error={error}
    >
      <p className="op-step__summary">
        {team.name}
        {player && ` · ${playerLabel(player)}`}
      </p>
      <ul className="op-choices">
        {CARD_TYPES.map((cardType) => (
          <li key={cardType}>
            <button
              type="button"
              className={`op-choice op-choice--${cardType === 'yellow_card' ? 'yellow' : 'red'}`}
              aria-pressed={state.cardType === cardType}
              onClick={() => update({ cardType })}
            >
              <span className={`op-card-icon op-card-icon--${cardType}`} aria-hidden="true" />
              {cardType === 'yellow_card' ? 'Жёлтая' : 'Красная'}
            </button>
          </li>
        ))}
      </ul>
      <MinuteInput value={state.minute} onChange={(minute) => update({ minute })} />
    </WizardFrame>
  )
}
