"""Схемы ручек матча и ленты событий: /api/matches и /api/events."""

import uuid
from datetime import datetime
from typing import Self

from pydantic import BaseModel, ConfigDict

from app import models
from app.models import MatchEventType, MatchStatus
from app.schemas.common import MatchShort, PlayerShort
from app.services.match_clock import MatchClock, match_clock

# MatchClock — dataclass из app.services.match_clock, как Score в common.py:
# Pydantic отдаёт его как обычную схему.
__all__ = [
    "EventUpdate",
    "Match",
    "MatchClock",
    "MatchEvent",
    "MatchListItem",
    "NewEvent",
    "RoundRef",
    "StatusChange",
    "TournamentRef",
]


class TournamentRef(BaseModel):
    """Короткая ссылка на турнир внутри матча."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class RoundRef(BaseModel):
    """Короткая ссылка на тур внутри матча."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    number: int
    title: str


class MatchEvent(BaseModel):
    """Событие в ленте матча: гол или карточка."""

    id: int
    minute: int
    type: MatchEventType
    team_id: int
    """Команда игрока, а не та, кому засчитан гол: у автогола они разные."""
    player: PlayerShort
    assist: PlayerShort | None
    is_own_goal: bool
    client_id: uuid.UUID | None
    """UUID, который придумал телефон оператора. У событий не с телефона пусто."""

    @classmethod
    def from_model(cls, event: models.MatchEvent) -> Self:
        """Собирает ответ из события с загруженными игроком и ассистентом."""
        assist = event.assist_player
        return cls(
            id=event.id,
            minute=event.minute,
            type=event.type,
            team_id=event.player.team_id,
            player=PlayerShort.model_validate(event.player),
            assist=PlayerShort.model_validate(assist) if assist else None,
            is_own_goal=event.is_own_goal,
            client_id=event.client_id,
        )


class MatchListItem(MatchShort):
    """Матч в списке GET /api/matches: без турнира, составов и ленты."""

    clock: MatchClock | None
    """Игровое время без пауз. Нет у запланированных и отменённых матчей."""
    round: RoundRef | None

    @classmethod
    def from_model(cls, match: models.Match, *, now: datetime) -> Self:
        """Собирает ответ из матча с командами, событиями, туром и журналом."""
        short = MatchShort.from_model(match)
        return cls(
            **dict(short),
            clock=match_clock(
                status=match.status, changes=match.status_changes, now=now
            ),
            round=RoundRef.model_validate(match.round) if match.round else None,
        )


class Match(MatchListItem):
    """Матч целиком: счёт, игровое время, составы и лента событий."""

    tournament: TournamentRef
    home_players: list[PlayerShort]
    away_players: list[PlayerShort]
    events: list[MatchEvent]
    """По минуте, при равной минуте — по времени создания."""

    @classmethod
    def from_model(cls, match: models.Match, *, now: datetime) -> Self:
        """Собирает ответ из матча, загруженного с MATCH_DETAILS из роутера."""
        item = MatchListItem.from_model(match, now=now)
        # В порядке появления: два гола на одной минуте показываем так,
        # как их записал оператор. id — на случай одинакового времени
        # у событий из одной транзакции.
        events = sorted(
            match.events, key=lambda event: (event.minute, event.created_at, event.id)
        )
        return cls(
            **dict(item),
            tournament=TournamentRef.model_validate(match.tournament),
            home_players=_squad(match.home_team),
            away_players=_squad(match.away_team),
            events=[MatchEvent.from_model(event) for event in events],
        )


def _squad(team: models.Team) -> list[PlayerShort]:
    """Состав команды по номеру, игроки без номера — в конце по имени."""
    players = sorted(
        team.players,
        key=lambda player: (player.number is None, player.number, player.full_name),
    )
    return [PlayerShort.model_validate(player) for player in players]


class NewEvent(BaseModel):
    """Тело POST /api/matches/{id}/events."""

    type: MatchEventType
    minute: int | None = None
    """Не передали — сервер подставит текущую минуту матча (clock.minute)."""
    player_id: int
    assist_player_id: int | None = None
    is_own_goal: bool = False
    client_id: uuid.UUID | None = None
    """Для офлайн-очереди: повторный запрос с тем же client_id
    не создаёт второе событие."""


class EventUpdate(BaseModel):
    """Тело PATCH /api/events/{id}: только те поля, которые нужно исправить.

    client_id не меняется: по нему телефон узнаёт уже отправленное событие.
    """

    type: MatchEventType | None = None
    minute: int | None = None
    player_id: int | None = None
    assist_player_id: int | None = None
    is_own_goal: bool | None = None


class StatusChange(BaseModel):
    """Тело PATCH /api/matches/{id}/status."""

    status: MatchStatus
