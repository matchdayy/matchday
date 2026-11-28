"""Тела запросов ручек администратора: турниры, туры, матчи календаря.

У каждой сущности две схемы: для создания все поля обязательны,
для PATCH любое поле можно не присылать. Прислать null можно только
в поля, которые и в базе бывают пустыми (место матча, тур матча):
null в названии турнира — ошибка 422, а не «стереть название».
"""

from datetime import date
from typing import Annotated, Any, ClassVar, Self

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)
from pydantic_core import PydanticCustomError

TournamentName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]
Sport = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)
]
RoundTitle = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)
]
Venue = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]
# В турнире не бывает сотен туров, а в базе номер — SmallInteger.
RoundNumber = Annotated[int, Field(ge=1, le=999)]

DATES_ORDER_ERROR = "Турнир не может закончиться раньше, чем начался"
SAME_TEAMS_ERROR = "Команда не может играть сама с собой"


class _StrictPatch(BaseModel):
    """Основа для тел PATCH: null разрешён только в полях из NULLABLE."""

    model_config = ConfigDict(extra="forbid")

    NULLABLE: ClassVar[frozenset[str]] = frozenset()

    @model_validator(mode="before")
    @classmethod
    def _reject_nulls(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        nulls = [
            key
            for key, value in data.items()
            if value is None and key in cls.model_fields and key not in cls.NULLABLE
        ]
        if nulls:
            raise PydanticCustomError(
                "null_not_allowed",
                "Поле не может быть пустым: {fields}",
                {"fields": ", ".join(sorted(nulls))},
            )
        return data

    def changes(self) -> dict[str, Any]:
        """Только присланные поля: их и нужно поменять в базе."""
        return self.model_dump(exclude_unset=True)


class TournamentCreate(BaseModel):
    """POST /api/tournaments."""

    model_config = ConfigDict(extra="forbid")

    name: TournamentName
    sport: Sport
    """Вид спорта латиницей: football, basketball, volleyball."""
    start_date: date
    end_date: date

    @model_validator(mode="after")
    def _check_dates(self) -> Self:
        if self.end_date < self.start_date:
            raise PydanticCustomError("dates_order", DATES_ORDER_ERROR)
        return self


class TournamentUpdate(_StrictPatch):
    """PATCH /api/tournaments/{id}. Порядок дат проверяет ручка: ей видны обе."""

    name: TournamentName | None = None
    sport: Sport | None = None
    start_date: date | None = None
    end_date: date | None = None


class RoundCreate(BaseModel):
    """POST /api/tournaments/{id}/rounds."""

    model_config = ConfigDict(extra="forbid")

    number: RoundNumber
    title: RoundTitle
    """Как показывать тур: «Тур 1», «Полуфинал»."""
    deadline: AwareDatetime
    """С часовым поясом: иначе непонятно, по чьим часам закрывать составы."""


class RoundUpdate(_StrictPatch):
    """PATCH /api/rounds/{id}."""

    number: RoundNumber | None = None
    title: RoundTitle | None = None
    deadline: AwareDatetime | None = None


class MatchCreate(BaseModel):
    """POST /api/tournaments/{id}/matches. Статус здесь не задаётся."""

    model_config = ConfigDict(extra="forbid")

    home_team_id: int
    away_team_id: int
    starts_at: AwareDatetime
    venue: Venue | None = None
    round_id: int | None = None

    @model_validator(mode="after")
    def _check_teams(self) -> Self:
        if self.home_team_id == self.away_team_id:
            raise PydanticCustomError("same_teams", SAME_TEAMS_ERROR)
        return self


class MatchUpdate(_StrictPatch):
    """PATCH /api/matches/{id}. Одинаковые команды проверяет ручка: ей видны обе."""

    NULLABLE: ClassVar[frozenset[str]] = frozenset({"venue", "round_id"})

    home_team_id: int | None = None
    away_team_id: int | None = None
    starts_at: AwareDatetime | None = None
    venue: Venue | None = None
    round_id: int | None = None
