"""Исправление и удаление событий ленты: /api/events/{id}.

Добавление события живёт в routers/matches.py (POST /api/matches/{id}/events),
но проверяется теми же правилами из app/services/match_events.py.

Исправлять и удалять события можно и в завершённом матче: так исправляются
ошибки оператора. Счёт и таблица пересчитаются сами, а фэнтези-очки закрытого
тура — нет, они зафиксированы при закрытии.
"""

import dataclasses

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app import models
from app.auth import require_role
from app.database import get_db
from app.models import User, UserRole
from app.schemas.match import EventUpdate, MatchEvent
from app.services.match_events import (
    EVENT_PLAYERS,
    EventFields,
    EventRuleError,
    check_event,
)

router = APIRouter(prefix="/api/events", tags=["Матчи"])

# Поля, которые в PATCH можно не передавать, но нельзя стереть: без них
# события не бывает. assist_player_id стереть можно — передача не обязательна.
REQUIRED_FIELDS = ("type", "minute", "player_id", "is_own_goal")


async def load_event_or_404(*, db: AsyncSession, event_id: int) -> models.MatchEvent:
    """Событие с игроком и ассистентом, прочитанное из базы заново."""
    event = await db.scalar(
        select(models.MatchEvent)
        .where(models.MatchEvent.id == event_id)
        .options(*EVENT_PLAYERS)
        # Событие могло остаться в сессии со старыми полями после правки.
        .execution_options(populate_existing=True)
    )
    if event is None:
        raise HTTPException(status_code=404, detail="Событие не найдено")
    return event


async def check_event_or_422(
    *, db: AsyncSession, match: models.Match, fields: EventFields
) -> None:
    """Проверяет событие по правилам ленты и переводит нарушение в ответ 422."""
    try:
        await check_event(db=db, match=match, fields=fields)
    except EventRuleError as error:
        raise HTTPException(status_code=422, detail=str(error))


@router.patch("/{event_id}")
async def update_event(
    event_id: int,
    body: EventUpdate,
    db: AsyncSession = Depends(get_db),
    _operator: User = Depends(require_role(UserRole.OPERATOR)),
) -> MatchEvent:
    """Исправляет событие: меняются только переданные поля.

    Правила те же, что при добавлении, но статус матча не важен:
    исправить можно и событие завершённого матча.
    """
    event = await load_event_or_404(db=db, event_id=event_id)
    changes = body.model_dump(exclude_unset=True)
    for name in REQUIRED_FIELDS:
        if name in changes and changes[name] is None:
            raise HTTPException(
                status_code=422, detail=f"Поле {name} не может быть пустым"
            )
    current = EventFields(
        type=event.type,
        minute=event.minute,
        player_id=event.player_id,
        assist_player_id=event.assist_player_id,
        is_own_goal=event.is_own_goal,
    )
    match = await db.get(models.Match, event.match_id)
    await check_event_or_422(
        db=db, match=match, fields=dataclasses.replace(current, **changes)
    )
    for name, value in changes.items():
        setattr(event, name, value)
    await db.commit()
    return MatchEvent.from_model(await load_event_or_404(db=db, event_id=event_id))


@router.delete("/{event_id}", status_code=204)
async def delete_event(
    event_id: int,
    db: AsyncSession = Depends(get_db),
    _operator: User = Depends(require_role(UserRole.OPERATOR)),
) -> None:
    """Удаляет ошибочное событие. Счёт пересчитается по оставшейся ленте."""
    event = await db.get(models.MatchEvent, event_id)
    if event is None:
        raise HTTPException(status_code=404, detail="Событие не найдено")
    await db.delete(event)
    await db.commit()
