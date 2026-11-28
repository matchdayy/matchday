"""Схемы ручек /api/teams: ответы и тела запросов администратора."""

from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, StringConstraints, field_validator

from app import models
from app.schemas.common import PlayerShort, TeamShort

# Длины совпадают с колонками в app/models/team.py: слишком длинная строка
# должна получить 422 от схемы, а не 500 от базы.
TeamName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]
Url = Annotated[str, StringConstraints(max_length=500)]


class TournamentRef(BaseModel):
    """Турнир, к которому относится команда: только id и название."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class TeamListItem(TeamShort):
    """Команда в списке команд турнира."""

    players_count: int


class TeamPlayer(PlayerShort):
    """Игрок в составе команды."""

    photo_url: str | None


class Team(TeamShort):
    """Команда с турниром и составом."""

    tournament: TournamentRef
    players: list[TeamPlayer]
    """По номеру; игроки без номера — в конце, по имени."""

    @classmethod
    def from_model(cls, team: models.Team) -> Self:
        """Собирает ответ из команды с загруженными турниром и игроками."""
        players = sorted(
            team.players,
            key=lambda player: (
                player.number is None,
                player.number or 0,
                player.full_name,
                player.id,
            ),
        )
        return cls(
            id=team.id,
            name=team.name,
            logo_url=team.logo_url,
            tournament=TournamentRef.model_validate(team.tournament),
            players=[TeamPlayer.model_validate(player) for player in players],
        )


class TeamCreate(BaseModel):
    """Тело POST /api/teams."""

    tournament_id: int
    name: TeamName
    logo_url: Url | None = None


class TeamUpdate(BaseModel):
    """Тело PATCH /api/teams/{id}. Меняются только переданные поля."""

    name: TeamName | None = None
    logo_url: Url | None = None

    @field_validator("name", mode="before")
    @classmethod
    def name_not_null(cls, value: object) -> object:
        # Пропустить поле можно, а стереть название — нет: в базе оно обязательно.
        # Валидатор не срабатывает на значении по умолчанию, только на переданном.
        if value is None:
            raise ValueError("Название команды не может быть пустым")
        return value
