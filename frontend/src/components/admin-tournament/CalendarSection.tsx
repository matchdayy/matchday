import { useState, type FormEvent } from 'react'
import { Link } from 'react-router'
import {
  useCreateMatch,
  useDeleteMatch,
  useMatch,
  useRounds,
  useTournamentMatches,
  useTournamentTeams,
  useUpdateMatch,
} from '../../api/hooks'
import type { MatchInput, MatchShort, Round, TeamListItem } from '../../api/types'
import { ErrorState } from '../ErrorState'
import { Button, Card, EmptyState, Loading, MatchStatusBadge, formatMatchDay, formatMatchTime } from '../ui'
import { ConfirmAction, Field, FormError, fromLocalInput, toLocalInput } from '../admin'

// Календарь матчей турнира по дате: время, место, хозяева, гости, тур, статус.
export function CalendarSection({ tournamentId }: { tournamentId: number }) {
  const matches = useTournamentMatches(tournamentId)
  const teams = useTournamentTeams(tournamentId)
  const rounds = useRounds(tournamentId)
  const [creating, setCreating] = useState(false)

  const ready = teams.data && rounds.data
  const enoughTeams = (teams.data?.length ?? 0) >= 2

  return (
    <section className="section">
      <div className="section__header">
        <h2>Календарь</h2>
        {!creating && ready && (
          <Button variant="primary" onClick={() => setCreating(true)} disabled={!enoughTeams}>
            Добавить матч
          </Button>
        )}
      </div>
      <div className="stack">
        {ready && !enoughTeams && (
          <p className="text-muted">
            Чтобы добавить матч, нужны хотя бы две команды — их можно завести в блоке{' '}
            <a href="#rosters">«Команды и игроки»</a>.
          </p>
        )}
        {creating && teams.data && rounds.data && (
          <Card>
            <CreateMatch
              tournamentId={tournamentId}
              teams={teams.data}
              rounds={rounds.data}
              onDone={() => setCreating(false)}
            />
          </Card>
        )}
        {(matches.isPending || teams.isPending || rounds.isPending) && <Loading />}
        {matches.isError && <ErrorState error={matches.error} onRetry={() => matches.refetch()} />}
        {teams.isError && <ErrorState error={teams.error} onRetry={() => teams.refetch()} />}
        {rounds.isError && <ErrorState error={rounds.error} onRetry={() => rounds.refetch()} />}
        {matches.data?.length === 0 && !creating && <EmptyState>Матчей пока нет.</EmptyState>}
        {matches.data && teams.data && rounds.data && (
          <MatchDays tournamentId={tournamentId} matches={matches.data} teams={teams.data} rounds={rounds.data} />
        )}
      </div>
    </section>
  )
}

type Lists = { tournamentId: number; teams: TeamListItem[]; rounds: Round[] }

// Сервер отдаёт матчи по времени начала — делим их на дни, не меняя порядок.
function MatchDays({ matches, ...lists }: Lists & { matches: MatchShort[] }) {
  const days: { day: string; matches: MatchShort[] }[] = []
  for (const match of matches) {
    const day = formatMatchDay(match.starts_at)
    const last = days[days.length - 1]
    if (last?.day === day) last.matches.push(match)
    else days.push({ day, matches: [match] })
  }

  return (
    <>
      {days.map(({ day, matches: dayMatches }, index) => (
        <div key={`${day}-${index}`}>
          <h3 className="section__subtitle">{day}</h3>
          <ul className="list">
            {dayMatches.map((match) => (
              <li key={match.id}>
                <MatchItem match={match} {...lists} />
              </li>
            ))}
          </ul>
        </div>
      ))}
    </>
  )
}

function CreateMatch({ tournamentId, teams, rounds, onDone }: Lists & { onDone: () => void }) {
  const create = useCreateMatch(tournamentId)
  const openRound = rounds.find((round) => round.closed_at === null)
  return (
    <MatchForm
      title="Новый матч"
      teams={teams}
      rounds={rounds}
      initial={{
        home_team_id: teams[0].id,
        away_team_id: teams[1].id,
        starts_at: '',
        venue: null,
        round_id: openRound?.id ?? null,
      }}
      submitLabel="Добавить"
      pending={create.isPending}
      error={create.error}
      onSubmit={(input) => create.mutate(input, { onSuccess: onDone })}
      onCancel={onDone}
    />
  )
}

function MatchItem({ match, tournamentId, teams, rounds }: Lists & { match: MatchShort }) {
  // В списке матчей турнира тура нет — он есть только в полном матче.
  const details = useMatch(match.id)
  const [editing, setEditing] = useState(false)
  const update = useUpdateMatch(tournamentId)
  const remove = useDeleteMatch(tournamentId)
  const round = details.data?.round

  if (editing && details.data) {
    return (
      <Card>
        <MatchForm
          title={`Изменить: ${match.home_team.name} — ${match.away_team.name}`}
          teams={teams}
          rounds={rounds}
          initial={{
            home_team_id: match.home_team.id,
            away_team_id: match.away_team.id,
            starts_at: match.starts_at,
            venue: match.venue,
            round_id: round?.id ?? null,
          }}
          submitLabel="Сохранить"
          pending={update.isPending}
          error={update.error}
          onSubmit={(input) => update.mutate({ id: match.id, ...input }, { onSuccess: () => setEditing(false) })}
          onCancel={() => {
            update.reset()
            setEditing(false)
          }}
        />
      </Card>
    )
  }

  const meta = [match.venue ?? 'Место не указано', details.data ? (round?.title ?? 'Без тура') : null]
    .filter(Boolean)
    .join(' · ')

  return (
    <Card className="admin-item" accent={match.status === 'live' ? 'live' : undefined}>
      <div className="row">
        <MatchStatusBadge status={match.status} />
        <span className="text-muted text-small">{formatMatchTime(match.starts_at)}</span>
      </div>
      <p className="admin-item__title">
        {match.home_team.name} — {match.away_team.name}
      </p>
      <p className="admin-item__meta">{meta}</p>
      <div className="admin-actions">
        <Button onClick={() => setEditing(true)} disabled={!details.data}>
          Изменить
        </Button>
        <ConfirmAction
          label="Удалить"
          question={`Удалить матч ${match.home_team.name} — ${match.away_team.name}?`}
          explanation="Матч с событиями удалить нельзя — его отменяют на экране оператора."
          confirmLabel="Удалить матч"
          pending={remove.isPending}
          error={remove.error}
          onConfirm={() => remove.mutate(match.id)}
        />
        <Link className="button" to={`/operator/matches/${match.id}`}>
          Оператор
        </Link>
      </div>
    </Card>
  )
}

type MatchFormProps = {
  title: string
  teams: TeamListItem[]
  rounds: Round[]
  initial: MatchInput
  submitLabel: string
  pending: boolean
  error: Error | null
  onSubmit: (input: MatchInput) => void
  onCancel: () => void
}

function MatchForm({ title, teams, rounds, initial, submitLabel, pending, error, onSubmit, onCancel }: MatchFormProps) {
  const [homeId, setHomeId] = useState(String(initial.home_team_id))
  const [awayId, setAwayId] = useState(String(initial.away_team_id))
  const [startsAt, setStartsAt] = useState(toLocalInput(initial.starts_at))
  const [venue, setVenue] = useState(initial.venue ?? '')
  const [roundId, setRoundId] = useState(initial.round_id === null ? '' : String(initial.round_id))

  const submit = (event: FormEvent) => {
    event.preventDefault()
    onSubmit({
      home_team_id: Number(homeId),
      away_team_id: Number(awayId),
      starts_at: fromLocalInput(startsAt),
      venue: venue.trim() || null,
      round_id: roundId === '' ? null : Number(roundId),
    })
  }

  const teamOptions = teams.map((team) => (
    <option key={team.id} value={team.id}>
      {team.name}
    </option>
  ))

  return (
    <form className="admin-form" onSubmit={submit}>
      <h3 className="admin-form__title">{title}</h3>
      <div className="admin-form__fields">
        <Field label="Хозяева">
          <select className="input" value={homeId} onChange={(e) => setHomeId(e.target.value)}>
            {teamOptions}
          </select>
        </Field>
        <Field label="Гости">
          <select className="input" value={awayId} onChange={(e) => setAwayId(e.target.value)}>
            {teamOptions}
          </select>
        </Field>
        <Field label="Дата и время">
          <input
            className="input"
            type="datetime-local"
            value={startsAt}
            onChange={(e) => setStartsAt(e.target.value)}
            required
          />
        </Field>
        <Field label="Место">
          <input
            className="input"
            value={venue}
            onChange={(e) => setVenue(e.target.value)}
            maxLength={200}
            placeholder="Спортзал корпуса А"
          />
        </Field>
        <Field label="Тур">
          <select className="input" value={roundId} onChange={(e) => setRoundId(e.target.value)}>
            <option value="">Без тура</option>
            {rounds.map((round) => (
              <option key={round.id} value={round.id}>
                {round.title}
                {round.closed_at ? ' (закрыт)' : ''}
              </option>
            ))}
          </select>
        </Field>
      </div>
      <FormError error={error} />
      <div className="admin-actions">
        <Button type="submit" variant="primary" disabled={pending}>
          {pending ? 'Сохраняем…' : submitLabel}
        </Button>
        <Button onClick={onCancel} disabled={pending}>
          Отмена
        </Button>
      </div>
    </form>
  )
}
