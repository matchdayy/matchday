import { Link } from 'react-router'
import type { Match, VoteResults } from '../../api/types'
import { Card, cx } from '../ui'
import { pluralVotes, teamName } from './voteText'

// Результаты полосками: сколько процентов голосов у каждого игрока.
// Голоса посчитал сервер и уже отсортировал, здесь только доля для ширины полосы.
export function VoteBars({ results, match }: { results: VoteResults; match: Match }) {
  const total = results.results.reduce((sum, row) => sum + row.votes, 0)
  if (total === 0) return <p className="text-muted">Голосов пока нет.</p>
  const topVotes = results.results[0].votes

  return (
    <Card>
      <ol className="vote-bars">
        {results.results.map((row) => {
          const percent = Math.round((row.votes / total) * 100)
          const mine = row.player.id === results.my_vote_player_id
          return (
            <li key={row.player.id} className={cx('vote-bar', row.votes === topVotes && 'vote-bar--leader')}>
              <div className="vote-bar__head">
                <span className="vote-bar__who">
                  <Link to={`/players/${row.player.id}`}>{row.player.full_name}</Link>
                  <span className="vote-bar__team"> · {teamName(match, row.team_id)}</span>
                  {mine && <span className="vote-bar__team"> · ваш голос</span>}
                </span>
                <span className="vote-bar__value">{percent}%</span>
              </div>
              <div
                className="vote-bar__track"
                role="img"
                aria-label={`${percent}%, ${row.votes} ${pluralVotes(row.votes)}`}
              >
                <div className="vote-bar__fill" style={{ width: `${percent}%` }} />
              </div>
            </li>
          )
        })}
      </ol>
      <p className="vote-bars__total">
        Всего {total} {pluralVotes(total)}
      </p>
    </Card>
  )
}
