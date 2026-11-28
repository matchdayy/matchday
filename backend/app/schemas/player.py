"""Схемы ручек /api/players: ответы и тела запросов администратора."""

from typing import Annotated, Self

from pydantic import BaseModel, Field, StringConstraints, field_validator

from app import models
from app.schemas.common import PlayerShort, TeamShort
from app.services.player_stats import PlayerStats

# Длины и диапазоны совпадают с колонками и ограничениями в app/models/player.py:
# неверное значение должно получить 422 от схемы, а не 500 от базы.
FullName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)
]
Position = Annotated[str, StringConstraints(max_length=30)]
Url = Annotated[str, StringConstraints(max_length=500)]
Number = Annotated[int, Field(ge=0, le=99)]
Price = Annotated[int, Field(ge=1, le=20)]


class Player(PlayerShort):
    """Игрок с командой и статистикой по ленте событий."""

    photo_url: str | None
    team: TeamShort
    # PlayerStats — dataclass из app.services.player_stats, как Score
    # в common.py: Pydantic отдаёт его как обычную схему.
    stats: PlayerStats

    @classmethod
    def from_model(cls, player: models.Player, *, stats: PlayerStats) -> Self:
        """Собирает ответ из игрока с загруженной командой."""
        return cls(
            id=player.id,
            full_name=player.full_name,
            number=player.number,
            position=player.position,
            photo_url=player.photo_url,
            team=TeamShort.model_validate(player.team),
            stats=stats,
        )


class PlayerCreate(BaseModel):
    """Тело POST /api/players."""

    team_id: int
    full_name: FullName
    position: Position | None = None
    number: Number | None = None
    photo_url: Url | None = None
    price: Price | None = None
    """Цена в фэнтези-лиге. Не передали — останется цена по умолчанию из модели."""


class PlayerUpdate(BaseModel):
    """Тело PATCH /api/players/{id}. Меняются только переданные поля."""

    full_name: FullName | None = None
    number: Number | None = None
    position: Position | None = None
    photo_url: Url | None = None
    price: Price | None = None
    """Поле fantasy_price в модели игрока."""

    @field_validator("full_name", "price", mode="before")
    @classmethod
    def required_not_null(cls, value: object) -> object:
        # Пропустить поле можно, а стереть имя или цену — нет: в базе они
        # обязательны. Валидатор срабатывает только на переданном значении.
        if value is None:
            raise ValueError("Поле нельзя очистить")
        return value
