"""Ручки игроков: карточка игрока со статистикой и правка для администратора.

Читать может кто угодно, добавлять, менять и удалять — только администратор.
Статистика не хранится, а считается по ленте событий в app/services/player_stats.py.
"""

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import exists, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app import models
from app.auth import require_role
from app.database import get_db
from app.models import UserRole
from app.routers.db_errors import commit_or_409
from app.schemas.player import Player, PlayerCreate, PlayerUpdate
from app.services.player_stats import load_player_stats

router = APIRouter(prefix="/api/players", tags=["Игроки"])

admin_only = [Depends(require_role(UserRole.ADMIN))]

NUMBER_TAKEN = "Этот номер в команде уже занят"
PLAYER_IN_USE = "У игрока есть события в матчах или фэнтези-очки, удалить его нельзя"


async def _load_player_or_404(*, db: AsyncSession, player_id: int) -> models.Player:
    player = await db.scalar(
        select(models.Player)
        .where(models.Player.id == player_id)
        .options(selectinload(models.Player.team))
        # Игрока могли только что изменить в этой же сессии: перечитываем из базы.
        .execution_options(populate_existing=True)
    )
    if player is None:
        raise HTTPException(status_code=404, detail="Игрок не найден")
    return player


async def _player_response(*, db: AsyncSession, player_id: int) -> Player:
    player = await _load_player_or_404(db=db, player_id=player_id)
    stats = await load_player_stats(db=db, player_id=player.id)
    return Player.from_model(player, stats=stats)


async def _number_taken(
    *, db: AsyncSession, team_id: int, number: int | None, except_player_id: int | None
) -> bool:
    # Игроков без номера в команде может быть сколько угодно.
    if number is None:
        return False
    query = select(models.Player.id).where(
        models.Player.team_id == team_id, models.Player.number == number
    )
    if except_player_id is not None:
        query = query.where(models.Player.id != except_player_id)
    return await db.scalar(select(exists(query))) or False


async def _player_in_use(*, db: AsyncSession, player_id: int) -> bool:
    """Есть ли у игрока события матчей или строки журнала фэнтези-очков."""
    has_events = exists().where(
        or_(
            models.MatchEvent.player_id == player_id,
            models.MatchEvent.assist_player_id == player_id,
        )
    )
    # Очки закрытого тура не должны меняться, а журнал удалился бы вместе
    # с игроком. Очки за выход на поле есть и у игроков без событий.
    has_points = exists().where(models.FantasyPointsEntry.player_id == player_id)
    return await db.scalar(select(or_(has_events, has_points))) or False


@router.get("/{player_id}")
async def get_player(player_id: int, db: AsyncSession = Depends(get_db)) -> Player:
    """Игрок, его команда и статистика: голы, передачи, карточки."""
    return await _player_response(db=db, player_id=player_id)


@router.post("", status_code=status.HTTP_201_CREATED, dependencies=admin_only)
async def create_player(
    body: PlayerCreate, db: AsyncSession = Depends(get_db)
) -> Player:
    """Добавляет игрока в команду. Только для администратора."""
    if await db.get(models.Team, body.team_id) is None:
        raise HTTPException(status_code=404, detail="Команда не найдена")
    if await _number_taken(
        db=db, team_id=body.team_id, number=body.number, except_player_id=None
    ):
        raise HTTPException(status_code=409, detail=NUMBER_TAKEN)
    fields = body.model_dump(exclude={"price"})
    if body.price is not None:
        fields["fantasy_price"] = body.price
    player = models.Player(**fields)
    db.add(player)
    await commit_or_409(db=db, detail=NUMBER_TAKEN)
    return await _player_response(db=db, player_id=player.id)


@router.patch("/{player_id}", dependencies=admin_only)
async def update_player(
    player_id: int, body: PlayerUpdate, db: AsyncSession = Depends(get_db)
) -> Player:
    """Меняет данные игрока и его цену в фэнтези-лиге. Только для администратора."""
    player = await _load_player_or_404(db=db, player_id=player_id)
    changes = body.model_dump(exclude_unset=True)
    if "price" in changes:
        changes["fantasy_price"] = changes.pop("price")
    if "number" in changes and await _number_taken(
        db=db,
        team_id=player.team_id,
        number=changes["number"],
        except_player_id=player.id,
    ):
        raise HTTPException(status_code=409, detail=NUMBER_TAKEN)
    for field, value in changes.items():
        setattr(player, field, value)
    await commit_or_409(db=db, detail=NUMBER_TAKEN)
    return await _player_response(db=db, player_id=player_id)


@router.delete(
    "/{player_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=admin_only
)
async def delete_player(player_id: int, db: AsyncSession = Depends(get_db)) -> Response:
    """Удаляет игрока. Только для администратора.

    Игрока с событиями удалить нельзя — 409: иначе поменялись бы счёт
    и таблица, которые считаются по событиям.
    """
    player = await _load_player_or_404(db=db, player_id=player_id)
    if await _player_in_use(db=db, player_id=player_id):
        raise HTTPException(status_code=409, detail=PLAYER_IN_USE)
    await db.delete(player)
    await commit_or_409(db=db, detail=PLAYER_IN_USE)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
