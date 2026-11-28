// Экран игрока (#43): имя, номер, позиция, команда и статистика.

import { useParams } from 'react-router'
import { usePlayer } from '../api/hooks'
import { ErrorState } from '../components/ErrorState'
import { PageHeader } from '../components/PageHeader'
import { TeamName } from '../components/TeamName'
import { PlayerStats } from '../components/player/PlayerStats'
import { Loading } from '../components/ui'

export function PlayerPage() {
  const id = Number(useParams().id)
  const player = usePlayer(id)

  if (player.isPending) return <Loading />
  if (player.isError) return <ErrorState error={player.error} onRetry={() => player.refetch()} />

  const { data } = player
  const meta = [data.position ?? 'позиция не указана', data.number !== null ? `№${data.number}` : null]
    .filter(Boolean)
    .join(' · ')

  return (
    <>
      <PageHeader
        title={data.full_name}
        subtitle={
          <>
            {meta} · <TeamName team={data.team} link />
          </>
        }
      />

      <section className="section">
        <h2>Статистика</h2>
        <PlayerStats stats={data.stats} />
      </section>
    </>
  )
}
