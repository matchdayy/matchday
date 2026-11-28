import { Link } from 'react-router'
import type { MatchShort, PointsEntry } from '../../api/types'
import { REASON_LABELS, formatPoints } from '../fantasy-squad/labels'
import { EmptyState, cx } from '../ui'

type Props = {
  entries: PointsEntry[]
  // Матчи турнира — чтобы подписать группу «ФТМИ — КТУ · 2:1». Нет — подпись «Матч»
  matches: MatchShort[]
}

// Журнал начислений за тур: строки сгруппированы по матчам, у каждой — игрок, за что,
// минута и очки; внизу итог тура. Очки начислил бэкенд при закрытии тура, итог — просто
// сумма показанных строк, поэтому он всегда совпадает с тем, что видно в журнале.
export function PointsJournal({ entries, matches }: Props) {
  if (entries.length === 0) {
    return <EmptyState>За этот тур очков нет: ни один игрок состава не сыграл.</EmptyState>
  }

  const matchById = new Map(matches.map((match) => [match.id, match]))
  const groups = new Map<number, PointsEntry[]>()
  entries.forEach((entry) => groups.set(entry.match_id, [...(groups.get(entry.match_id) ?? []), entry]))
  const total = entries.reduce((sum, entry) => sum + entry.points, 0)

  return (
    <>
      {[...groups].map(([matchId, rows]) => (
        <section key={matchId} className="card card--flush journal-group">
          <Link to={`/matches/${matchId}`} className="journal-group__match">
            <MatchTitle match={matchById.get(matchId)} />
            <span className="journal-group__go" aria-hidden="true">
              →
            </span>
          </Link>
          <ul className="journal-list">
            {rows.map((entry) => (
              <li key={entry.id} className="journal-row">
                <div className="journal-row__body">
                  <p className="journal-row__player">{entry.player.full_name}</p>
                  <p className="journal-row__reason">
                    {REASON_LABELS[entry.reason]}
                    {entry.minute !== null && ` · ${entry.minute}′`}
                  </p>
                </div>
                <p
                  className={cx(
                    'journal-row__points',
                    entry.points > 0 && 'journal-row__points--plus',
                    entry.points < 0 && 'journal-row__points--minus',
                  )}
                >
                  {formatPoints(entry.points)}
                </p>
              </li>
            ))}
          </ul>
        </section>
      ))}
      <p className="journal-total">
        <span>Итог тура</span>
        <strong>{formatPoints(total)}</strong>
      </p>
    </>
  )
}

function MatchTitle({ match }: { match: MatchShort | undefined }) {
  if (!match) return <span>Матч</span>
  return (
    <span>
      {match.home_team.name} — {match.away_team.name}
      {match.score && (
        <span className="journal-group__score">
          {' '}
          · {match.score.home}:{match.score.away}
        </span>
      )}
    </span>
  )
}
