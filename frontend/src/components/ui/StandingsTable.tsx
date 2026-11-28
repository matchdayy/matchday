import type { ReactNode } from 'react'
import type { TableRow } from '../../api/types'
import { TeamName } from '../TeamName'
import { Card } from './Card'

type Props = {
  // Строки — как пришли с сервера: он уже посчитал очки и отсортировал.
  rows: TableRow[]
  // Подпись под таблицей, например «Матчей ещё не было»
  note?: ReactNode
}

// Турнирная таблица. На телефоне видны место, команда, игры и очки,
// победы, ничьи, поражения и мячи — от 600 px (классы standings__wide).
export function StandingsTable({ rows, note }: Props) {
  return (
    <Card flush>
      <table className="standings">
        <thead>
          <tr>
            <th className="standings__position" scope="col">
              <abbr title="Место">#</abbr>
            </th>
            <th className="standings__team" scope="col">
              Команда
            </th>
            <th scope="col">
              <abbr title="Игры">И</abbr>
            </th>
            <th className="standings__wide" scope="col">
              <abbr title="Победы">В</abbr>
            </th>
            <th className="standings__wide" scope="col">
              <abbr title="Ничьи">Н</abbr>
            </th>
            <th className="standings__wide" scope="col">
              <abbr title="Поражения">П</abbr>
            </th>
            <th className="standings__wide" scope="col">
              Мячи
            </th>
            <th className="standings__points" scope="col">
              Очки
            </th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <StandingsRow key={row.team.id} row={row} />
          ))}
        </tbody>
      </table>
      {note && <p className="standings-note">{note}</p>}
    </Card>
  )
}

// Строка таблицы: место, команда (ссылка на её страницу), очки справа.
export function StandingsRow({ row }: { row: TableRow }) {
  return (
    <tr>
      <td className="standings__position">{row.position}</td>
      <td className="standings__team">
        <TeamName team={row.team} link />
      </td>
      <td>{row.played}</td>
      <td className="standings__wide">{row.won}</td>
      <td className="standings__wide">{row.drawn}</td>
      <td className="standings__wide">{row.lost}</td>
      <td className="standings__wide">
        {row.goals_for}:{row.goals_against}
      </td>
      <td className="standings__points">{row.points}</td>
    </tr>
  )
}
