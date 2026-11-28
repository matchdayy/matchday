import type { MatchShort } from '../../api/types'
import { EmptyState, MatchCard } from '../ui'

type Group = { title: string; matches: MatchShort[] }

// Делим матчи на «Идут сейчас», «Предстоящие» и «Завершённые». Сервер отдаёт их по времени
// начала; завершённые разворачиваем, чтобы последний сыгранный был сверху.
// Отменённые матчи — в конце «Завершённых»: играть их уже не будут.
function groupMatches(matches: MatchShort[]): Group[] {
  const live = matches.filter((m) => m.status === 'live' || m.status === 'paused')
  const upcoming = matches.filter((m) => m.status === 'scheduled')
  const finished = matches.filter((m) => m.status === 'finished').reverse()
  const cancelled = matches.filter((m) => m.status === 'cancelled')
  return [
    { title: 'Идут сейчас', matches: live },
    { title: 'Предстоящие', matches: upcoming },
    { title: 'Завершённые', matches: [...finished, ...cancelled] },
  ]
}

export function MatchList({ matches }: { matches: MatchShort[] }) {
  if (matches.length === 0) return <EmptyState>Матчей пока нет.</EmptyState>

  return (
    <>
      {groupMatches(matches)
        .filter((group) => group.matches.length > 0)
        .map((group) => (
          <div key={group.title}>
            <h3 className="section__subtitle">{group.title}</h3>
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
