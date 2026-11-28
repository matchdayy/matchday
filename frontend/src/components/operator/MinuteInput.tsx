import { Button } from '../ui'
import { MAX_MINUTE, MIN_MINUTE, clampMinute } from './matchHelpers'

type Props = {
  value: number
  onChange: (minute: number) => void
}

// Минута события: уже подставлена по игровому времени, поправить — кнопками −1 / +1,
// без экранной клавиатуры.
export function MinuteInput({ value, onChange }: Props) {
  return (
    <div>
      <p className="op-step__progress" id="op-minute-label">
        Минута
      </p>
      <div className="op-minute" role="group" aria-labelledby="op-minute-label">
        <Button
          onClick={() => onChange(clampMinute(value - 1))}
          disabled={value <= MIN_MINUTE}
          aria-label="На минуту раньше"
        >
          −1
        </Button>
        <output className="op-minute__value" aria-live="polite">
          {value}′
        </output>
        <Button
          onClick={() => onChange(clampMinute(value + 1))}
          disabled={value >= MAX_MINUTE}
          aria-label="На минуту позже"
        >
          +1
        </Button>
      </div>
    </div>
  )
}
