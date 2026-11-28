"""Ручки администратора: матчи календаря турнира.

Здесь заводится расписание: кто с кем, когда, где и в каком туре.
Статус матча здесь не меняется — для этого есть ручка оператора.
Читающие ручки матча живут в routers/matches.py.
"""

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import exists, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app import models
from app.auth import require_role
from app.database import get_db
from app.models import UserRole
from app.routers.tournaments import get_tournament_or_404
from app.schemas.admin import SAME_TEAMS_ERROR, MatchCreate, MatchUpdate
from app.schemas.common import MatchShort
from app.services.score import EVENTS_WITH_PLAYERS

router = APIRouter(
    tags=["Администрирование"],
    dependencies=[Depends(require_role(UserRole.ADMIN))],
)

DELETE_WITH_EVENTS_ERROR = "У матча уже есть события. Сначала отмените матч."
CHANGE_TEAMS_WITH_EVENTS_ERROR = (
    "У матча уже есть события, команды поменять нельзя. Сначала отмените матч."
)


@router.post(
    "/api/tournaments/{tournament_id}/matches", status_code=status.HTTP_201_CREATED
)
async def create_match(
    tournament_id: int, body: MatchCreate, db: AsyncSession = Depends(get_db)
) -> MatchShort:
    """Добавляет матч в календарь турнира. Матч создаётся запланированным."""
    await get_tournament_or_404(db=db, tournament_id=tournament_id)
    await _check_teams(
        db=db,
        tournament_id=tournament_id,
        team_ids=[body.home_team_id, body.away_team_id],
    )
    await _check_round(db=db, tournament_id=tournament_id, round_id=body.round_id)
    match = models.Match(tournament_id=tournament_id, **body.model_dump())
    db.add(match)
    await db.commit()
    return await _match_short(db=db, match_id=match.id)


@router.patch("/api/matches/{match_id}")
async def update_match(
    match_id: int, body: MatchUpdate, db: AsyncSession = Depends(get_db)
) -> MatchShort:
    """Меняет присланные поля матча: команды, время, место, тур."""
    match = await _match_or_404(db=db, match_id=match_id)
    changes = body.changes()
    home_team_id = changes.get("home_team_id", match.home_team_id)
    away_team_id = changes.get("away_team_id", match.away_team_id)
    if home_team_id == away_team_id:
        raise HTTPException(status_code=422, detail=SAME_TEAMS_ERROR)
    teams_changed = (home_team_id, away_team_id) != (
        match.home_team_id,
        match.away_team_id,
    )
    if teams_changed:
        # События привязаны к игрокам старых команд: со сменой команд
        # лента и счёт перестали бы сходиться.
        if await _has_events(db=db, match_id=match_id):
            raise HTTPException(status_code=409, detail=CHANGE_TEAMS_WITH_EVENTS_ERROR)
        await _check_teams(
            db=db,
            tournament_id=match.tournament_id,
            team_ids=[home_team_id, away_team_id],
        )
    if "round_id" in changes and changes["round_id"] != match.round_id:
        await _check_round(
            db=db, tournament_id=match.tournament_id, round_id=changes["round_id"]
        )
    for field, value in changes.items():
        setattr(match, field, value)
    await db.commit()
    return await _match_short(db=db, match_id=match_id)


@router.delete("/api/matches/{match_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_match(match_id: int, db: AsyncSession = Depends(get_db)) -> Response:
    """Удаляет матч из календаря. Матч с событиями не удаляется — его отменяют."""
    match = await _match_or_404(db=db, match_id=match_id)
    if await _has_events(db=db, match_id=match_id):
        raise HTTPException(status_code=409, detail=DELETE_WITH_EVENTS_ERROR)
    await db.delete(match)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


async def _match_or_404(*, db: AsyncSession, match_id: int) -> models.Match:
    match = await db.get(models.Match, match_id)
    if match is None:
        raise HTTPException(status_code=404, detail="Матч не найден")
    return match


async def _has_events(*, db: AsyncSession, match_id: int) -> bool:
    query = select(exists().where(models.MatchEvent.match_id == match_id))
    return bool(await db.scalar(query))


async def _check_teams(
    *, db: AsyncSession, tournament_id: int, team_ids: list[int]
) -> None:
    """Обе команды существуют и играют в этом турнире, иначе 422."""
    found = set(
        await db.scalars(
            select(models.Team.id).where(
                models.Team.id.in_(team_ids),
                models.Team.tournament_id == tournament_id,
            )
        )
    )
    missing = [team_id for team_id in team_ids if team_id not in found]
    if missing:
        raise HTTPException(
            status_code=422,
            detail=f"Команда с id {missing[0]} не играет в этом турнире",
        )


async def _check_round(
    *, db: AsyncSession, tournament_id: int, round_id: int | None
) -> None:
    """Тур из этого турнира и ещё не закрыт. Матч без тура — тоже можно."""
    if round_id is None:
        return
    round_ = await db.get(models.Round, round_id)
    if round_ is None or round_.tournament_id != tournament_id:
        raise HTTPException(
            status_code=422, detail=f"Тур с id {round_id} не из этого турнира"
        )
    # Очки закрытого тура уже начислены и больше не пересчитываются:
    # новый матч в нём так и остался бы без фэнтези-очков.
    if round_.closed_at is not None:
        raise HTTPException(
            status_code=409, detail="Тур уже закрыт, матчи в него не добавляются"
        )


async def _match_short(*, db: AsyncSession, match_id: int) -> MatchShort:
    match = await db.scalar(
        select(models.Match)
        .where(models.Match.id == match_id)
        .options(
            selectinload(models.Match.home_team),
            selectinload(models.Match.away_team),
            EVENTS_WITH_PLAYERS,
        )
        .execution_options(populate_existing=True)
    )
    return MatchShort.from_model(match)
