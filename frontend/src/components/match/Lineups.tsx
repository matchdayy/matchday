import { Link } from 'react-router'
import type { Match, PlayerShort, TeamShort } from '../../api/types'
import { TeamName } from '../TeamName'
import { Card } from '../ui'
import './match.css'

// Составы двух команд: на телефоне друг под другом, шире — рядом.
// Порядок игроков — как прислал сервер: по номеру, без номера в конце.
export function Lineups({ match }: { match: Match }) {
  return (
    <div className="grid grid--2">
      <TeamLineup team={match.home_team} players={match.home_players} />
      <TeamLineup team={match.away_team} players={match.away_players} />
    </div>
  )
}

function TeamLineup({ team, players }: { team: TeamShort; players: PlayerShort[] }) {
  return (
    <Card flush>
      <h3 className="lineup__team">
        <TeamName team={team} link />
      </h3>
      {players.length === 0 ? (
        <p className="lineup__empty">Состав пока не заявлен.</p>
      ) : (
        <ul className="lineup">
          {players.map((player) => (
            <li key={player.id}>
              <Link className="lineup__player" to={`/players/${player.id}`}>
                <span className="lineup__number">{player.number ?? '—'}</span>
                <span className="lineup__name">{player.full_name}</span>
                {player.position && <span className="lineup__position">{player.position}</span>}
              </Link>
            </li>
          ))}
        </ul>
      )}
    </Card>
  )
}
