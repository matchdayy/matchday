// Фэнтези: участник собирает состав на ближайший незакрытый тур.
// Страница открыта всем: гостю — приглашение войти и правила, вошедшему без команды —
// создание команды, с командой — сбор состава. Прошлые туры можно открыть только для просмотра.
// Все числа правил — из useFantasyRules. Проверки на фронтенде только подсказывают,
// окончательно состав проверяет сервер.

import { useState, type ReactNode } from 'react'
import { Link, useLocation, useParams } from 'react-router'
import {
  useFantasyPlayers,
  useFantasyRules,
  useMe,
  useMyFantasyTeam,
  useMyLineup,
  useRounds,
  useTournament,
} from '../api/hooks'
import type { FantasyPlayer, FantasyRules, Lineup, Round } from '../api/types'
import { ErrorState } from '../components/ErrorState'
import { PageHeader } from '../components/PageHeader'
import { CreateTeamForm } from '../components/fantasy-squad/CreateTeamForm'
import '../components/fantasy-squad/fantasy-squad.css'
import { PointsRules } from '../components/fantasy-squad/PointsRules'
import { RoundTabs } from '../components/fantasy-squad/RoundTabs'
import { SquadBuilder } from '../components/fantasy-squad/SquadBuilder'
import { Card, EmptyState, Loading } from '../components/ui'

export function FantasyPage() {
  const id = Number(useParams().id)
  const tournament = useTournament(id)
  const me = useMe()

  return (
    <>
      <PageHeader
        title="Фэнтези"
        subtitle={tournament.data && <Link to={`/tournaments/${id}`}>{tournament.data.name}</Link>}
        actions={
          <Link className="button" to={`/tournaments/${id}/fantasy/rating`}>
            Рейтинг
          </Link>
        }
      />
      {tournament.isError && <ErrorState error={tournament.error} onRetry={() => tournament.refetch()} />}
      {me.isPending && <Loading />}
      {me.isError && <ErrorState error={me.error} onRetry={() => me.refetch()} />}
      {me.data === null && <GuestInvite />}
      {me.data && <MyFantasy tournamentId={id} />}
      <RulesBlock />
    </>
  )
}

function GuestInvite() {
  const location = useLocation()
  const next = encodeURIComponent(location.pathname)

  return (
    <Card className="squad-guest">
      <h2>Соберите свою команду</h2>
      <p>
        Выберите игроков турнира в свой фэнтези-состав и получайте очки за их голы и передачи. Чтобы сохранить
        состав, нужно войти.
      </p>
      <div className="squad-guest__buttons">
        <Link className="button button--primary" to={`/login?next=${next}`}>
          Войти
        </Link>
        <Link className="button" to={`/register?next=${next}`}>
          Регистрация
        </Link>
      </div>
    </Card>
  )
}

function RulesBlock() {
  const rules = useFantasyRules()
  if (!rules.data) return null
  return <PointsRules rules={rules.data} />
}

function MyFantasy({ tournamentId }: { tournamentId: number }) {
  const team = useMyFantasyTeam(tournamentId)
  const rules = useFantasyRules()
  const rounds = useRounds(tournamentId)
  const players = useFantasyPlayers(tournamentId)

  const failed = [team, rules, rounds, players].find((query) => query.isError)
  if (failed) return <ErrorState error={failed.error} onRetry={() => failed.refetch()} />
  if (team.data === null) return <CreateTeamForm tournamentId={tournamentId} />
  if (!team.data || !rules.data || !rounds.data || !players.data) return <Loading />

  return (
    <>
      <div className="squad-team">
        <p className="squad-team__name">{team.data.name}</p>
        <Link to={`/fantasy/teams/${team.data.id}/points`}>Журнал очков</Link>
      </div>
      {rounds.data.length === 0 ? (
        <EmptyState>Туров пока нет. Когда администратор добавит тур, здесь можно будет собрать состав.</EmptyState>
      ) : (
        <Rounds rounds={rounds.data} rules={rules.data} players={players.data} />
      )}
    </>
  )
}

function isLocked(round: Round): boolean {
  return round.closed_at !== null || Date.now() >= Date.parse(round.deadline)
}

function roundNote(round: Round): string {
  if (round.closed_at) return 'очки начислены'
  if (isLocked(round)) return 'приём закрыт'
  return 'открыт'
}

type RoundsProps = { rounds: Round[]; rules: FantasyRules; players: FantasyPlayer[] }

function Rounds({ rounds, rules, players }: RoundsProps) {
  const sorted = [...rounds].sort((a, b) => a.number - b.number)
  // По умолчанию — ближайший незакрытый тур; если закрыты все — последний.
  const defaultRound = sorted.find((round) => round.closed_at === null) ?? sorted[sorted.length - 1]
  const [selectedId, setSelectedId] = useState<number | null>(null)
  const round = sorted.find((r) => r.id === selectedId) ?? defaultRound
  const index = sorted.indexOf(round)
  const previousRound = index > 0 ? sorted[index - 1] : null

  return (
    <>
      {sorted.length > 1 && (
        <RoundTabs
          label="Тур"
          rounds={sorted}
          selectedId={round.id}
          onSelect={setSelectedId}
          note={roundNote}
        />
      )}
      <RoundLineup key={round.id} round={round} previousRound={previousRound} rules={rules} players={players} />
    </>
  )
}

type RoundLineupProps = { round: Round; previousRound: Round | null; rules: FantasyRules; players: FantasyPlayer[] }

function RoundLineup({ round, previousRound, rules, players }: RoundLineupProps) {
  const lineup = useMyLineup(round.id)

  if (lineup.isPending) return <Loading />
  if (lineup.isError) return <ErrorState error={lineup.error} onRetry={() => lineup.refetch()} />

  const builder = (previous: Lineup | null) => (
    <SquadBuilder
      round={round}
      rules={rules}
      players={players}
      lineup={lineup.data}
      previous={previous && previousRound ? { title: previousRound.title, lineup: previous } : null}
    />
  )

  // Состава на открытый тур ещё нет — подгружаем прошлый, чтобы предложить его за основу.
  if (lineup.data === null && previousRound && !isLocked(round)) {
    return <WithLineup roundId={previousRound.id}>{builder}</WithLineup>
  }
  return builder(null)
}

function WithLineup({ roundId, children }: { roundId: number; children: (lineup: Lineup | null) => ReactNode }) {
  const lineup = useMyLineup(roundId)
  if (lineup.isPending) return <Loading />
  // Не загрузился прошлый состав — не беда, просто не предлагаем его.
  return children(lineup.data ?? null)
}
