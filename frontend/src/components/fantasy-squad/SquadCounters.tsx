import type { FantasyRules } from '../../api/types'
import { cx } from '../ui'
import type { SquadState } from './squad'

// Счётчики «Стоимость 43 из 50» и «Игроков 4 из 5» с полоской заполнения.
export function SquadCounters({ state, rules }: { state: SquadState; rules: FantasyRules }) {
  return (
    <div className="squad-counters">
      <Counter label="Стоимость" value={state.totalPrice} limit={rules.budget} />
      <Counter label="Игроков" value={state.count} limit={rules.squad_size} />
    </div>
  )
}

function Counter({ label, value, limit }: { label: string; value: number; limit: number }) {
  const over = value > limit
  const percent = Math.min(100, Math.round((value / Math.max(limit, 1)) * 100))

  return (
    <div className={cx('squad-counter', over && 'squad-counter--over')}>
      <p className="squad-counter__text">
        {label}{' '}
        <strong className="squad-counter__value">
          {value} из {limit}
        </strong>
      </p>
      <div className="squad-counter__bar" aria-hidden="true">
        <span style={{ width: `${percent}%` }} />
      </div>
    </div>
  )
}
