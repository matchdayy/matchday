import type { FantasyRules } from '../../api/types'
import { REASON_LABELS, REASON_ORDER, formatPoints } from './labels'

// Правила и таблица очков — свёрнутыми, чтобы не мешать собирать состав.
// Все числа из useFantasyRules: правило меняется на бэкенде, и текст здесь меняется сам.
export function PointsRules({ rules }: { rules: FantasyRules }) {
  const reasons = REASON_ORDER.filter((reason) => reason in rules.points)

  return (
    <details className="card squad-rules">
      <summary>Правила и очки</summary>
      <p>
        В составе {rules.squad_size} игроков. Сумма их стоимостей — не больше {rules.budget}, из одной команды — не
        больше {rules.max_per_team}. Очки начисляются, когда администратор закрывает тур. Если на тур не прислать
        состав, засчитается последний из прошлых туров.
      </p>
      <table className="squad-rules__table">
        <tbody>
          {reasons.map((reason) => (
            <tr key={reason}>
              <th scope="row">{REASON_LABELS[reason]}</th>
              <td>{formatPoints(rules.points[reason])}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </details>
  )
}
