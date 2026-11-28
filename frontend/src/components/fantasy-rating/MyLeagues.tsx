import { useState, type FormEvent } from 'react'
import { Link, useLocation, useNavigate } from 'react-router'
import { ApiError } from '../../api/client'
import { useCreateLeague, useJoinLeague, useMe, useMyFantasyTeam, useMyLeagues } from '../../api/hooks'
import { ErrorState } from '../ErrorState'
import { Button, Card, Loading } from '../ui'

// Как FantasyName и LeagueJoin в backend/app/schemas/fantasy.py
const MAX_NAME_LENGTH = 50
const MAX_CODE_LENGTH = 12

// Блок «Мои лиги» на странице рейтинга: свои лиги, создание и вступление по коду.
// Ручки лиг закрыты, поэтому гостю — только приглашение войти.
export function MyLeagues({ tournamentId }: { tournamentId: number }) {
  const me = useMe()
  const location = useLocation()

  return (
    <section className="section" aria-labelledby="my-leagues-title">
      <h2 id="my-leagues-title">Мои лиги</h2>
      {me.data === null && (
        <p className="text-muted">
          Лига — это рейтинг только для своих: друзей, группы, этажа общежития.{' '}
          <Link to={`/login?next=${encodeURIComponent(location.pathname)}`}>Войдите</Link>, чтобы создать лигу или
          вступить по коду.
        </p>
      )}
      {me.data && <Leagues tournamentId={tournamentId} />}
    </section>
  )
}

function Leagues({ tournamentId }: { tournamentId: number }) {
  const team = useMyFantasyTeam(tournamentId)
  const leagues = useMyLeagues(tournamentId)

  if (team.isError) return <ErrorState error={team.error} onRetry={() => team.refetch()} />
  if (leagues.isError) return <ErrorState error={leagues.error} onRetry={() => leagues.refetch()} />
  if (team.isPending || leagues.isPending) return <Loading />

  // Лига объединяет фэнтези-команды, поэтому без своей команды в лигу не попасть.
  if (team.data === null) {
    return (
      <p className="text-muted">
        Чтобы создать лигу или вступить в неё, сначала{' '}
        <Link to={`/tournaments/${tournamentId}/fantasy`}>создайте фэнтези-команду</Link>.
      </p>
    )
  }

  return (
    <div className="leagues">
      {leagues.data.length === 0 ? (
        <p className="text-muted">Вы пока не состоите ни в одной лиге.</p>
      ) : (
        <ul className="list">
          {leagues.data.map((league) => (
            <li key={league.id}>
              <Card to={`/fantasy/leagues/${league.id}`} className="league-card">
                <span className="league-card__name">{league.name}</span>
                <span className="text-small text-muted">
                  {membersLabel(league.members_count)}
                  {league.invite_code && ` · код ${league.invite_code}`}
                </span>
              </Card>
            </li>
          ))}
        </ul>
      )}
      <div className="leagues__forms">
        <CreateLeagueForm tournamentId={tournamentId} />
        <JoinLeagueForm />
      </div>
    </div>
  )
}

function membersLabel(count: number): string {
  const mod10 = count % 10
  const mod100 = count % 100
  let word = 'участников'
  if (mod10 === 1 && mod100 !== 11) word = 'участник'
  else if (mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14)) word = 'участника'
  return `${count} ${word}`
}

function errorText(error: unknown): string {
  return error instanceof ApiError ? error.detail : 'Не получилось. Проверьте связь и попробуйте ещё раз.'
}

function CreateLeagueForm({ tournamentId }: { tournamentId: number }) {
  const [name, setName] = useState('')
  const create = useCreateLeague(tournamentId)
  const navigate = useNavigate()

  const submit = (event: FormEvent) => {
    event.preventDefault()
    // На странице лиги сразу виден код приглашения — его и нужно отправить друзьям.
    create.mutate(name.trim(), { onSuccess: (league) => navigate(`/fantasy/leagues/${league.id}`) })
  }

  return (
    <form className="card league-form" onSubmit={submit}>
      <label className="league-form__field">
        <span className="league-form__label">Создать лигу</span>
        <input
          className="input"
          placeholder="Название лиги"
          value={name}
          maxLength={MAX_NAME_LENGTH}
          autoComplete="off"
          onChange={(e) => {
            setName(e.target.value)
            create.reset()
          }}
        />
      </label>
      {create.isError && (
        <p className="text-danger text-small" role="alert">
          {errorText(create.error)}
        </p>
      )}
      <Button type="submit" variant="primary" block disabled={!name.trim() || create.isPending}>
        {create.isPending ? 'Создаём…' : 'Создать лигу'}
      </Button>
    </form>
  )
}

function JoinLeagueForm() {
  const [code, setCode] = useState('')
  const join = useJoinLeague()
  const navigate = useNavigate()

  const submit = (event: FormEvent) => {
    event.preventDefault()
    join.mutate(code.trim().toUpperCase(), { onSuccess: (league) => navigate(`/fantasy/leagues/${league.id}`) })
  }

  return (
    <form className="card league-form" onSubmit={submit}>
      <label className="league-form__field">
        <span className="league-form__label">Вступить по коду</span>
        <input
          className="input league-form__code"
          placeholder="Например, ABCD2345"
          value={code}
          maxLength={MAX_CODE_LENGTH}
          autoComplete="off"
          autoCapitalize="characters"
          spellCheck={false}
          onChange={(e) => {
            setCode(e.target.value)
            join.reset()
          }}
        />
      </label>
      {join.isError && (
        <p className="text-danger text-small" role="alert">
          {errorText(join.error)}
        </p>
      )}
      <Button type="submit" block disabled={!code.trim() || join.isPending}>
        {join.isPending ? 'Проверяем код…' : 'Вступить'}
      </Button>
    </form>
  )
}
