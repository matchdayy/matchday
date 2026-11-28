import { Link } from 'react-router'
import type { RatingRow } from '../../api/types'
import { EmptyState, cx } from '../ui'

type Props = {
  rows: RatingRow[]
  // Чью строку подсветить; null — гость
  myUserId: number | null
}

// Рейтинг фэнтези: место, команда с владельцем, очки за последний закрытый тур и всего.
// Очки и места считает бэкенд — здесь только показываем. Общий рейтинг и рейтинг лиги
// выглядят одинаково. Таблица по стилям турнирной (.standings из UI-kit).
export function RatingTable({ rows, myUserId }: Props) {
  if (rows.length === 0) return <EmptyState>Фэнтези-команд пока нет.</EmptyState>

  return (
    <div className="card card--flush">
      <table className="standings rating-table">
        <thead>
          <tr>
            <th className="standings__position" scope="col">
              <abbr title="Место">#</abbr>
            </th>
            <th className="standings__team" scope="col">
              Команда
            </th>
            <th className="rating-table__last" scope="col">
              <abbr title="Очки за последний закрытый тур">За тур</abbr>
            </th>
            <th className="standings__points" scope="col">
              Всего
            </th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => {
            const mine = myUserId !== null && row.fantasy_team.owner.id === myUserId
            return (
              <tr key={row.fantasy_team.id} className={cx(mine && 'rating-table__mine')}>
                <td className="standings__position">{row.position}</td>
                <td className="standings__team">
                  <Link to={`/fantasy/teams/${row.fantasy_team.id}/points`}>{row.fantasy_team.name}</Link>
                  <span className="rating-table__owner">
                    {row.fantasy_team.owner.display_name}
                    {mine && <span className="rating-table__you"> · вы</span>}
                  </span>
                </td>
                <td className="rating-table__last">{row.last_round_points}</td>
                <td className="standings__points">{row.points}</td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
