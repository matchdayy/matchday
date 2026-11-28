import { useState } from 'react'
import { useNavigate } from 'react-router'
import { useDeleteTournament, useUpdateTournament } from '../../api/hooks'
import type { Tournament } from '../../api/types'
import { Button, Card, TournamentStatusBadge, formatDateRange, formatSport } from '../ui'
import { ConfirmAction } from '../admin'
import { TournamentForm } from './TournamentForm'

// Данные турнира с «Изменить» и «Удалить». После удаления — обратно к списку турниров.
export function TournamentDetails({ tournament }: { tournament: Tournament }) {
  const [editing, setEditing] = useState(false)
  const update = useUpdateTournament()
  const remove = useDeleteTournament()
  const navigate = useNavigate()

  if (editing) {
    return (
      <Card>
        <TournamentForm
          title="Изменить турнир"
          initial={tournament}
          submitLabel="Сохранить"
          pending={update.isPending}
          error={update.error}
          onSubmit={(input) =>
            update.mutate({ id: tournament.id, ...input }, { onSuccess: () => setEditing(false) })
          }
          onCancel={() => {
            update.reset()
            setEditing(false)
          }}
        />
      </Card>
    )
  }

  return (
    <Card className="admin-item">
      <div className="row">
        <TournamentStatusBadge status={tournament.status} />
        <span className="text-muted text-small">{formatSport(tournament.sport)}</span>
      </div>
      <p>{formatDateRange(tournament.start_date, tournament.end_date)}</p>
      <div className="admin-actions">
        <Button onClick={() => setEditing(true)}>Изменить</Button>
        <ConfirmAction
          label="Удалить"
          question={`Удалить турнир «${tournament.name}»?`}
          explanation="Вместе с ним удалятся команды, игроки, матчи и туры, отменить это нельзя. Турнир, в матчах которого уже есть события, удалить не получится."
          confirmLabel="Удалить турнир"
          pending={remove.isPending}
          error={remove.error}
          // mutateAsync, а не onSuccess у mutate: после удаления турнир перечитывается с 404,
          // экран сменяется на «Не найдено», этот компонент размонтируется — и колбэк mutate
          // уже не вызвался бы. Ошибку удаления показывает ConfirmAction через remove.error.
          onConfirm={() =>
            remove.mutateAsync(tournament.id).then(
              () => navigate('/admin', { replace: true }),
              () => undefined,
            )
          }
        />
      </div>
    </Card>
  )
}
