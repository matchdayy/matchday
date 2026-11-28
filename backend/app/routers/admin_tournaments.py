"""Ручки администратора: создание, правка и удаление турниров.

Читающие ручки турниров живут в routers/tournaments.py и открыты всем,
здесь только то, что меняет данные, и только для администратора.
"""

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import delete, exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from app import models
from app.auth import require_role
from app.database import get_db
from app.models import UserRole
from app.routers.tournaments import get_tournament_or_404
from app.schemas.admin import DATES_ORDER_ERROR, TournamentCreate, TournamentUpdate
from app.schemas.tournament import Tournament
from app.services.tournament_status import today_utc

router = APIRouter(
    prefix="/api/tournaments",
    tags=["Администрирование"],
    dependencies=[Depends(require_role(UserRole.ADMIN))],
)


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_tournament(
    body: TournamentCreate, db: AsyncSession = Depends(get_db)
) -> Tournament:
    """Создаёт турнир. Конец раньше начала — 422."""
    tournament = models.Tournament(**body.model_dump())
    db.add(tournament)
    await db.commit()
    return Tournament.from_model(tournament, today=today_utc())


@router.patch("/{tournament_id}")
async def update_tournament(
    tournament_id: int, body: TournamentUpdate, db: AsyncSession = Depends(get_db)
) -> Tournament:
    """Меняет присланные поля турнира."""
    tournament = await get_tournament_or_404(db=db, tournament_id=tournament_id)
    for field, value in body.changes().items():
        setattr(tournament, field, value)
    # Даты проверяются после слияния: можно прислать только одну из них.
    if tournament.end_date < tournament.start_date:
        await db.rollback()
        raise HTTPException(status_code=422, detail=DATES_ORDER_ERROR)
    await db.commit()
    return Tournament.from_model(tournament, today=today_utc())


@router.delete("/{tournament_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_tournament(
    tournament_id: int, db: AsyncSession = Depends(get_db)
) -> Response:
    """Удаляет турнир со всеми командами, матчами и турами.

    Если в матчах турнира уже есть события, турнир не удаляется: это
    сыгранная история, её случайное удаление не вернуть.
    """
    await get_tournament_or_404(db=db, tournament_id=tournament_id)
    if await _has_events(db=db, tournament_id=tournament_id):
        raise HTTPException(
            status_code=409,
            detail="В матчах турнира уже есть события, удалить его нельзя",
        )
    # Команды, игроки, матчи, туры и фэнтези удаляются каскадом в базе.
    await db.execute(
        delete(models.Tournament).where(models.Tournament.id == tournament_id)
    )
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


async def _has_events(*, db: AsyncSession, tournament_id: int) -> bool:
    query = select(
        exists().where(
            models.MatchEvent.match_id == models.Match.id,
            models.Match.tournament_id == tournament_id,
        )
    )
    return bool(await db.scalar(query))
