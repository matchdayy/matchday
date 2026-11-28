"""Ручки матча: список, карточка, смена статуса и добавление события.

Счёт и игровое время нигде не хранятся: счёт считается по голам из ленты
(app/services/score.py), время — по журналу смены статусов
(app/services/match_clock.py). Ручки только достают данные и собирают ответ.
"""

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from sqlalchemy.orm.interfaces import LoaderOption

from app import models
from app.auth import require_role
from app.database import get_db
from app.models import MatchStatus, User, UserRole
from app.routers.events import check_event_or_422, load_event_or_404
from app.schemas.match import Match, MatchEvent, MatchListItem, NewEvent, StatusChange
from app.services.match_clock import STATUS_CHANGES, match_clock, record_status_change
from app.services.match_events import (
    MIN_MINUTE,
    STATUSES_OPEN_FOR_EVENTS,
    EventFields,
    can_change_status,
)
from app.services.score import EVENTS_WITH_PLAYERS

router = APIRouter(prefix="/api/matches", tags=["Матчи"])

# Что нужно для ответа в списке: команды и события для счёта, тур
# и журнал статусов для игрового времени.
MATCH_LIST: tuple[LoaderOption, ...] = (
    selectinload(models.Match.home_team),
    selectinload(models.Match.away_team),
    selectinload(models.Match.round),
    EVENTS_WITH_PLAYERS,
    STATUS_CHANGES,
)

# Для карточки матча — ещё турнир, составы и ассистенты в ленте.
MATCH_DETAILS: tuple[LoaderOption, ...] = (
    selectinload(models.Match.home_team).selectinload(models.Team.players),
    selectinload(models.Match.away_team).selectinload(models.Team.players),
    selectinload(models.Match.tournament),
    selectinload(models.Match.round),
    EVENTS_WITH_PLAYERS,
    selectinload(models.Match.events).selectinload(models.MatchEvent.assist_player),
    STATUS_CHANGES,
)


async def load_match_or_404(
    *, db: AsyncSession, match_id: int, options: tuple[LoaderOption, ...]
) -> models.Match:
    """Матч с нужными связями, прочитанный из базы заново."""
    match = await db.scalar(
        select(models.Match)
        .where(models.Match.id == match_id)
        .options(*options)
        # После смены статуса или новой записи матч уже лежит в сессии
        # со старой лентой: без этого её бы не перечитали.
        .execution_options(populate_existing=True)
    )
    if match is None:
        raise HTTPException(status_code=404, detail="Матч не найден")
    return match


@router.get("")
async def list_matches(
    status: MatchStatus | None = None, db: AsyncSession = Depends(get_db)
) -> list[MatchListItem]:
    """Все матчи по времени начала. Например, ?status=live — идущие сейчас."""
    query = (
        select(models.Match)
        .order_by(models.Match.starts_at, models.Match.id)
        .options(*MATCH_LIST)
    )
    if status is not None:
        query = query.where(models.Match.status == status)
    matches = await db.scalars(query)
    now = datetime.now(tz=UTC)
    return [MatchListItem.from_model(match, now=now) for match in matches]


@router.get("/{match_id}")
async def get_match(match_id: int, db: AsyncSession = Depends(get_db)) -> Match:
    """Матч целиком: счёт, игровое время, составы и лента событий."""
    match = await load_match_or_404(db=db, match_id=match_id, options=MATCH_DETAILS)
    return Match.from_model(match, now=datetime.now(tz=UTC))


@router.patch("/{match_id}/status")
async def change_status(
    match_id: int,
    body: StatusChange,
    db: AsyncSession = Depends(get_db),
    _operator: User = Depends(require_role(UserRole.OPERATOR)),
) -> Match:
    """Меняет статус матча и пишет переход в журнал игрового времени.

    Допустимо: scheduled → live или cancelled, live → paused или finished,
    paused → live или finished. Остальное — 409.
    """
    match = await load_match_or_404(db=db, match_id=match_id, options=(STATUS_CHANGES,))
    if not can_change_status(current=match.status, new=body.status):
        raise HTTPException(
            status_code=409,
            detail=f"Нельзя перевести матч из {match.status} в {body.status}",
        )
    record_status_change(match=match, status=body.status)
    await db.commit()
    return await get_match(match_id=match_id, db=db)


@router.post("/{match_id}/events", status_code=201)
async def add_event(
    match_id: int,
    body: NewEvent,
    response: Response,
    db: AsyncSession = Depends(get_db),
    _operator: User = Depends(require_role(UserRole.OPERATOR)),
) -> MatchEvent:
    """Добавляет гол или карточку в идущий матч или матч на паузе.

    Повтор с тем же client_id не создаёт второе событие, а отдаёт уже
    записанное с кодом 200: телефон оператора может спокойно отправить
    событие ещё раз после потери связи.
    """
    match = await load_match_or_404(db=db, match_id=match_id, options=(STATUS_CHANGES,))
    # Повтор проверяется раньше статуса: событие могло дойти до сервера,
    # а ответ потеряться, и за это время матч уже завершили.
    repeated = await _find_repeated(db=db, match_id=match_id, client_id=body.client_id)
    if repeated is not None:
        response.status_code = 200
        return repeated
    if match.status not in STATUSES_OPEN_FOR_EVENTS:
        raise HTTPException(
            status_code=409,
            detail="Добавлять события можно только в идущий матч или в матч на паузе",
        )
    fields = EventFields(
        type=body.type,
        minute=body.minute if body.minute is not None else _current_minute(match),
        player_id=body.player_id,
        assist_player_id=body.assist_player_id,
        is_own_goal=body.is_own_goal,
    )
    await check_event_or_422(db=db, match=match, fields=fields)
    return await _save_event(
        db=db, match_id=match_id, fields=fields, body=body, response=response
    )


def _current_minute(match: models.Match) -> int:
    clock = match_clock(
        status=match.status, changes=match.status_changes, now=datetime.now(tz=UTC)
    )
    return clock.minute if clock is not None else MIN_MINUTE


async def _find_repeated(
    *, db: AsyncSession, match_id: int, client_id: uuid.UUID | None
) -> MatchEvent | None:
    """Уже записанное событие с этим client_id. 409, если оно из другого матча."""
    if client_id is None:
        return None
    event_id = await db.scalar(
        select(models.MatchEvent.id).where(models.MatchEvent.client_id == client_id)
    )
    if event_id is None:
        return None
    event = await load_event_or_404(db=db, event_id=event_id)
    if event.match_id != match_id:
        raise HTTPException(
            status_code=409,
            detail="Событие с таким client_id уже записано в другом матче",
        )
    return MatchEvent.from_model(event)


async def _save_event(
    *,
    db: AsyncSession,
    match_id: int,
    fields: EventFields,
    body: NewEvent,
    response: Response,
) -> MatchEvent:
    event = models.MatchEvent(
        match_id=match_id,
        type=fields.type,
        minute=fields.minute,
        player_id=fields.player_id,
        assist_player_id=fields.assist_player_id,
        is_own_goal=fields.is_own_goal,
        client_id=body.client_id,
    )
    db.add(event)
    try:
        await db.commit()
    except IntegrityError:
        # Два одинаковых запроса пришли одновременно: оба не нашли client_id,
        # второй упёрся в уникальность в базе. Отдаём то, что записал первый.
        await db.rollback()
        repeated = await _find_repeated(
            db=db, match_id=match_id, client_id=body.client_id
        )
        if repeated is None:
            raise
        response.status_code = 200
        return repeated
    return MatchEvent.from_model(await load_event_or_404(db=db, event_id=event.id))
