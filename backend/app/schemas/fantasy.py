"""Схемы ручек туров и фэнтези-лиги."""

from datetime import datetime
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app import models
from app.models import FantasyPointsReason
from app.schemas.common import PlayerShort, TeamShort

# Названия фэнтези-команды и лиги: в базе до 50 символов.
FantasyName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)
]


class Round(BaseModel):
    """Тур турнира."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    tournament_id: int
    number: int
    title: str
    """Как показывать тур: «Тур 1», «Полуфинал»."""
    deadline: datetime
    """До этого момента можно менять фэнтези-составы."""
    closed_at: datetime | None
    """Тур закрыт администратором, очки зафиксированы. Пусто — тур открыт."""


class FantasyRules(BaseModel):
    """Правила фэнтези-лиги. Числа берутся из app/services/fantasy/rules.py."""

    squad_size: int
    budget: int
    """Наибольшая сумма стоимостей игроков в одном составе."""
    max_per_team: int
    """Сколько игроков одной реальной команды можно взять в состав."""
    points: dict[str, int]
    """Очки за каждую причину начисления: goal, assist, played и так далее."""


class FantasyPlayer(PlayerShort):
    """Игрок турнира с ценой для фэнтези-состава."""

    team: TeamShort
    price: int

    @classmethod
    def from_model(cls, player: models.Player) -> Self:
        """Собирает ответ из игрока с загруженной командой."""
        return cls(
            id=player.id,
            full_name=player.full_name,
            number=player.number,
            position=player.position,
            team=TeamShort.model_validate(player.team),
            price=player.fantasy_price,
        )


class FantasyOwner(BaseModel):
    """Владелец фэнтези-команды. Почту не отдаём: рейтинг виден всем."""

    id: int
    display_name: str


class FantasyTeam(BaseModel):
    """Фэнтези-команда пользователя в турнире."""

    id: int
    name: str
    tournament_id: int
    owner: FantasyOwner

    @classmethod
    def from_model(cls, team: models.FantasyTeam) -> Self:
        """Собирает ответ из команды с загруженным пользователем."""
        return cls(
            id=team.id,
            name=team.name,
            tournament_id=team.tournament_id,
            owner=FantasyOwner(id=team.user.id, display_name=team.user.display_name),
        )


class Lineup(BaseModel):
    """Состав фэнтези-команды на тур."""

    round_id: int
    players: list[FantasyPlayer]
    total_price: int
    """Сумма текущих цен игроков состава."""
    locked: bool
    """Дедлайн прошёл или тур закрыт: состав больше не меняется."""


class RatingRow(BaseModel):
    """Строка рейтинга турнира или лиги."""

    position: int
    fantasy_team: FantasyTeam
    points: int
    """Очки за все закрытые туры."""
    last_round_points: int
    """Очки за последний закрытый тур."""


class FantasyLeague(BaseModel):
    """Частная лига внутри турнира."""

    id: int
    name: str
    tournament_id: int
    invite_code: str | None
    """Код приглашения. Виден только участникам лиги, остальным — null."""
    members_count: int


class PointsEntry(BaseModel):
    """Строка журнала начислений фэнтези-очков."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    round_id: int
    player: PlayerShort
    points: int
    reason: FantasyPointsReason
    match_id: int
    event_id: int | None
    """Пусто у очков за «сыграл» и у событий, удалённых после закрытия тура."""
    minute: int | None


class FantasyTeamCreate(BaseModel):
    """POST /api/tournaments/{id}/fantasy/my-team."""

    model_config = ConfigDict(extra="forbid")

    name: FantasyName


class LineupUpdate(BaseModel):
    """PUT /api/rounds/{id}/fantasy/my-lineup."""

    model_config = ConfigDict(extra="forbid")

    # Число игроков проверяет validate_lineup с понятным текстом. Верхняя
    # граница здесь только для того, чтобы не принимать огромные списки.
    player_ids: list[int] = Field(max_length=50)


class LeagueCreate(BaseModel):
    """POST /api/tournaments/{id}/fantasy/leagues."""

    model_config = ConfigDict(extra="forbid")

    name: FantasyName


class LeagueJoin(BaseModel):
    """POST /api/fantasy/leagues/join."""

    model_config = ConfigDict(extra="forbid")

    # Код можно ввести строчными буквами и с пробелами по краям:
    # хранится он заглавными.
    invite_code: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, to_upper=True, min_length=1, max_length=12
        ),
    ]
