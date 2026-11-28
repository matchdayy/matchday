// Администрирование (#57): список турниров и создание нового. Закрыта RequireRole admin в App.tsx.

import { useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { useCreateTournament, useTournaments } from '../api/hooks'
import type { Tournament } from '../api/types'
import { TournamentForm } from '../components/admin-tournament/TournamentForm'
import { ErrorState } from '../components/ErrorState'
import { PageHeader } from '../components/PageHeader'
import {
  Button,
  Card,
  EmptyState,
  Loading,
  TournamentStatusBadge,
  formatDateRange,
  formatSport,
} from '../components/ui'

export function AdminPage() {
  const tournaments = useTournaments()
  const [creating, setCreating] = useState(false)

  return (
    <>
      <PageHeader title="Администрирование" />
      <nav className="admin-nav" aria-label="Разделы администрирования">
        <Link to="/admin/users">Пользователи и роли</Link>
      </nav>
      <section className="section">
        <div className="section__header">
          <h2>Турниры</h2>
          {!creating && (
            <Button variant="primary" onClick={() => setCreating(true)}>
              Создать турнир
            </Button>
          )}
        </div>
        <div className="stack">
          {creating && <CreateTournament onCancel={() => setCreating(false)} />}
          {tournaments.isPending && <Loading />}
          {tournaments.isError && <ErrorState error={tournaments.error} onRetry={() => tournaments.refetch()} />}
          {tournaments.data?.length === 0 && <EmptyState>Турниров пока нет.</EmptyState>}
          {tournaments.data && tournaments.data.length > 0 && (
            <ul className="list">
              {tournaments.data.map((tournament) => (
                <li key={tournament.id}>
                  <TournamentItem tournament={tournament} />
                </li>
              ))}
            </ul>
          )}
        </div>
      </section>
    </>
  )
}

// После создания сразу открываем турнир: дальше в нём заводят туры, команды и календарь.
function CreateTournament({ onCancel }: { onCancel: () => void }) {
  const create = useCreateTournament()
  const navigate = useNavigate()

  return (
    <Card>
      <TournamentForm
        title="Новый турнир"
        submitLabel="Создать"
        pending={create.isPending}
        error={create.error}
        onSubmit={(input) =>
          create.mutate(input, { onSuccess: (tournament) => navigate(`/admin/tournaments/${tournament.id}`) })
        }
        onCancel={onCancel}
      />
    </Card>
  )
}

function TournamentItem({ tournament }: { tournament: Tournament }) {
  return (
    <Card to={`/admin/tournaments/${tournament.id}`} className="admin-item">
      <div className="row">
        <TournamentStatusBadge status={tournament.status} />
        <span className="text-muted text-small">{formatSport(tournament.sport)}</span>
      </div>
      <p className="admin-item__title">{tournament.name}</p>
      <p className="admin-item__meta">{formatDateRange(tournament.start_date, tournament.end_date)}</p>
    </Card>
  )
}
