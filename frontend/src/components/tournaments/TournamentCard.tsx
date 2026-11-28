import type { Tournament } from '../../api/types'
import { Card, TournamentStatusBadge, formatDateRange, formatSport } from '../ui'

// Карточка турнира на главной: вся карточка — ссылка на страницу турнира.
export function TournamentCard({ tournament }: { tournament: Tournament }) {
  return (
    <Card to={`/tournaments/${tournament.id}`} className="stack">
      <div className="row">
        <TournamentStatusBadge status={tournament.status} />
        <span className="text-muted text-small">{formatSport(tournament.sport)}</span>
      </div>
      <h2 className="tournament-card__name">{tournament.name}</h2>
      <p className="text-muted">{formatDateRange(tournament.start_date, tournament.end_date)}</p>
    </Card>
  )
}
