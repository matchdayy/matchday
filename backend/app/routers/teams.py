"""Ручки команд: список команд турнира, команда с составом и правка для администратора.

Читать может кто угодно, создавать, менять и удалять — только администратор.
"""

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app import models
from app.auth import require_role
from app.database import get_db
from app.models import UserRole
from app.routers.db_errors import commit_or_409
from app.routers.tournaments import get_tournament_or_404
from app.schemas.team import Team, TeamCreate, TeamListItem, TeamUpdate

router = APIRouter(prefix="/api/teams", tags=["Команды"])

admin_only = [Depends(require_role(UserRole.ADMIN))]

NAME_TAKEN = "Команда с таким названием в турнире уже есть"
TEAM_HAS_MATCHES = "У команды есть матчи, сначала удалите их"


async def load_team_or_404(*, db: AsyncSession, team_id: int) -> models.Team:
    """Команда с турниром и игроками. Нет такой — 404."""
    team = await db.scalar(
        select(models.Team)
        .where(models.Team.id == team_id)
        .options(
            selectinload(models.Team.tournament), selectinload(models.Team.players)
        )
        # Команду могли только что изменить в этой же сессии: перечитываем
        # из базы, а не отдаём закешированный объект со старым составом.
        .execution_options(populate_existing=True)
    )
    if team is None:
        raise HTTPException(status_code=404, detail="Команда не найдена")
    return team


async def _name_taken(
    *, db: AsyncSession, tournament_id: int, name: str, except_team_id: int | None
) -> bool:
    query = select(models.Team.id).where(
        models.Team.tournament_id == tournament_id, models.Team.name == name
    )
    if except_team_id is not None:
        query = query.where(models.Team.id != except_team_id)
    return await db.scalar(select(exists(query))) or False


@router.get("")
async def list_teams(
    tournament_id: int, db: AsyncSession = Depends(get_db)
) -> list[TeamListItem]:
    """Команды турнира по алфавиту, с числом игроков."""
    await get_tournament_or_404(db=db, tournament_id=tournament_id)
    players_count = (
        select(func.count(models.Player.id))
        .where(models.Player.team_id == models.Team.id)
        .scalar_subquery()
    )
    rows = await db.execute(
        select(models.Team, players_count)
        .where(models.Team.tournament_id == tournament_id)
        .order_by(models.Team.name, models.Team.id)
    )
    return [
        TeamListItem(
            id=team.id, name=team.name, logo_url=team.logo_url, players_count=count
        )
        for team, count in rows
    ]


@router.get("/{team_id}")
async def get_team(team_id: int, db: AsyncSession = Depends(get_db)) -> Team:
    """Команда с турниром и составом. Игроки по номеру."""
    return Team.from_model(await load_team_or_404(db=db, team_id=team_id))


@router.post("", status_code=status.HTTP_201_CREATED, dependencies=admin_only)
async def create_team(body: TeamCreate, db: AsyncSession = Depends(get_db)) -> Team:
    """Создаёт команду в турнире. Только для администратора."""
    await get_tournament_or_404(db=db, tournament_id=body.tournament_id)
    if await _name_taken(
        db=db, tournament_id=body.tournament_id, name=body.name, except_team_id=None
    ):
        raise HTTPException(status_code=409, detail=NAME_TAKEN)
    team = models.Team(**body.model_dump())
    db.add(team)
    await commit_or_409(db=db, detail=NAME_TAKEN)
    return Team.from_model(await load_team_or_404(db=db, team_id=team.id))


@router.patch("/{team_id}", dependencies=admin_only)
async def update_team(
    team_id: int, body: TeamUpdate, db: AsyncSession = Depends(get_db)
) -> Team:
    """Меняет название или логотип команды. Только для администратора."""
    team = await load_team_or_404(db=db, team_id=team_id)
    changes = body.model_dump(exclude_unset=True)
    if "name" in changes and await _name_taken(
        db=db,
        tournament_id=team.tournament_id,
        name=changes["name"],
        except_team_id=team.id,
    ):
        raise HTTPException(status_code=409, detail=NAME_TAKEN)
    for field, value in changes.items():
        setattr(team, field, value)
    await commit_or_409(db=db, detail=NAME_TAKEN)
    return Team.from_model(await load_team_or_404(db=db, team_id=team_id))


@router.delete(
    "/{team_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=admin_only
)
async def delete_team(team_id: int, db: AsyncSession = Depends(get_db)) -> Response:
    """Удаляет команду вместе с составом. Только для администратора.

    Команду с матчами удалить нельзя — 409: иначе пропали бы матчи,
    а с ними счёт, таблица и статистика.
    """
    team = await load_team_or_404(db=db, team_id=team_id)
    has_matches = await db.scalar(
        select(
            exists().where(
                or_(
                    models.Match.home_team_id == team_id,
                    models.Match.away_team_id == team_id,
                )
            )
        )
    )
    if has_matches:
        raise HTTPException(status_code=409, detail=TEAM_HAS_MATCHES)
    await db.delete(team)
    await commit_or_409(db=db, detail=TEAM_HAS_MATCHES)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
