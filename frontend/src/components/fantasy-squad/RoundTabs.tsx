import type { Round } from '../../api/types'
import { cx } from '../ui'

type Props = {
  rounds: Round[]
  selectedId: number
  onSelect: (roundId: number) => void
  // Подпись под названием тура: «открыт», «закрыт»…
  note?: (round: Round) => string
  // Тур, который пока нельзя выбрать: в журнале очков — ещё не закрытый
  isDisabled?: (round: Round) => boolean
  label: string
}

// Переключатель тура. Кнопки, а не ссылки: тур — это состояние экрана, а не отдельная страница.
// Прокручивается вбок внутри себя, если туров много, — сама страница вбок не едет.
export function RoundTabs({ rounds, selectedId, onSelect, note, isDisabled, label }: Props) {
  return (
    <div className="round-tabs" role="group" aria-label={label}>
      {rounds.map((round) => (
        <button
          key={round.id}
          type="button"
          className={cx('round-tabs__tab', round.id === selectedId && 'round-tabs__tab--active')}
          aria-pressed={round.id === selectedId}
          disabled={isDisabled?.(round)}
          onClick={() => onSelect(round.id)}
        >
          <span>{round.title}</span>
          {note && <span className="round-tabs__note">{note(round)}</span>}
        </button>
      ))}
    </div>
  )
}
