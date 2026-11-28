import type { TournamentMatch } from '../../api/types'
import { EmptyState, MatchCard, StatusBadge } from '../ui'

type Group = { key: string; title: string; matches: TournamentMatch[] }

const NO_ROUND = 'Без тура'

function isInProgress(match: TournamentMatch) {
  return match.status === 'live' || match.status === 'paused'
}

// Группы по турам в порядке номера тура, матчи без тура — в конце. Внутри тура
// порядок с сервера — по времени начала.
function groupByRound(matches: TournamentMatch[]): Group[] {
  const groups = new Map<number | null, Group & { number: number }>()
  for (const match of matches) {
    const roundId = match.round?.id ?? null
    let group = groups.get(roundId)
    if (!group) {
      group = {
        key: roundId === null ? 'none' : String(roundId),
        title: match.round?.title ?? NO_ROUND,
        number: match.round?.number ?? Infinity,
        matches: [],
      }
      groups.set(roundId, group)
    }
    group.matches.push(match)
  }
  return [...groups.values()].sort((a, b) => a.number - b.number)
}

export function MatchList({ matches }: { matches: TournamentMatch[] }) {
  if (matches.length === 0) return <EmptyState>Матчей пока нет.</EmptyState>

  return (
    <>
      {groupByRound(matches).map((group) => (
        <div key={group.key}>
          <h3 className="section__subtitle match-list__round">
            {group.title}
            {/* Тур, в котором матч идёт прямо сейчас, видно ещё до карточек */}
            {group.matches.some(isInProgress) && <StatusBadge tone="live">Сейчас</StatusBadge>}
          </h3>
          <ul className="grid grid--2">
            {group.matches.map((match) => (
              <li key={match.id}>
                <MatchCard match={match} />
              </li>
            ))}
          </ul>
        </div>
      ))}
    </>
  )
}
