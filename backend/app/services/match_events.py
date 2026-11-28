"""Правила ленты событий и смены статуса матча.

Часть правил проверяет и база (ограничения ck_match_events_*), но её ошибка
дошла бы до клиента как 500. Поэтому те же правила проверяются здесь,
до записи, и ручка отвечает понятным текстом.
"""

from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import Match, MatchEvent, MatchEventType, MatchStatus, Player
from app.services.match_clock import MAX_MINUTE

MIN_MINUTE = 0

# Из какого статуса в какие можно перевести матч. Завершённый и отменённый
# матч обратно не открываются: ошибку в ленте исправляют правкой событий.
ALLOWED_TRANSITIONS: dict[MatchStatus, frozenset[MatchStatus]] = {
    MatchStatus.SCHEDULED: frozenset({MatchStatus.LIVE, MatchStatus.CANCELLED}),
    MatchStatus.LIVE: frozenset({MatchStatus.PAUSED, MatchStatus.FINISHED}),
    MatchStatus.PAUSED: frozenset({MatchStatus.LIVE, MatchStatus.FINISHED}),
}

# Новые события принимаются только у идущего матча. Пауза сюда входит:
# карточку в перерыве тоже нужно записать.
STATUSES_OPEN_FOR_EVENTS = frozenset({MatchStatus.LIVE, MatchStatus.PAUSED})

# Загрузка игрока и ассистента события для ответа API. Без неё
# в асинхронной сессии обращение к event.player упадёт с MissingGreenlet.
EVENT_PLAYERS = (
    selectinload(MatchEvent.player),
    selectinload(MatchEvent.assist_player),
)


class EventRuleError(ValueError):
    """Событие нарушает правила ленты. Текст ошибки можно показать оператору."""


@dataclass(frozen=True)
class EventFields:
    """Поля события, которые проверяются перед записью."""

    type: MatchEventType
    minute: int
    player_id: int
    assist_player_id: int | None
    is_own_goal: bool


def can_change_status(*, current: MatchStatus, new: MatchStatus) -> bool:
    """Допустим ли переход статуса матча."""
    return new in ALLOWED_TRANSITIONS.get(current, frozenset())


async def check_event(*, db: AsyncSession, match: Match, fields: EventFields) -> None:
    """Проверяет событие перед записью. Нарушение — EventRuleError."""
    if not MIN_MINUTE <= fields.minute <= MAX_MINUTE:
        raise EventRuleError(f"Минута должна быть от {MIN_MINUTE} до {MAX_MINUTE}")
    player = await db.get(Player, fields.player_id)
    if player is None or player.team_id not in (match.home_team_id, match.away_team_id):
        raise EventRuleError("Игрок не играет в этом матче")
    if fields.is_own_goal and fields.type != MatchEventType.GOAL:
        raise EventRuleError("Автоголом может быть только гол")
    if fields.assist_player_id is not None:
        await _check_assist(db=db, fields=fields, scorer=player)


async def _check_assist(
    *, db: AsyncSession, fields: EventFields, scorer: Player
) -> None:
    if fields.type != MatchEventType.GOAL:
        raise EventRuleError("У карточки не бывает ассистента")
    if fields.is_own_goal:
        raise EventRuleError("У автогола не бывает ассистента")
    if fields.assist_player_id == scorer.id:
        raise EventRuleError("Игрок не может отдать передачу сам себе")
    assist = await db.get(Player, fields.assist_player_id)
    if assist is None or assist.team_id != scorer.team_id:
        raise EventRuleError("Ассистент должен быть из той же команды, что и забивший")
