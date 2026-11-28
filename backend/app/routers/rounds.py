"""Туры: список, создание, правка, удаление и закрытие; правила фэнтези-лиги.

Расчёт очков живёт в app/services/fantasy, ручки только переводят
его ошибки в ответы API. Закрытый тур не меняется и не удаляется:
по нему уже начислены очки, и они не должны разойтись с туром.
"""

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app import models
from app.auth import require_role
from app.database import get_db
from app.models import User, UserRole
from app.routers.db_errors import commit_or_409
from app.routers.tournaments import get_tournament_or_404
from app.schemas.admin import RoundCreate, RoundUpdate
from app.schemas.fantasy import FantasyRules, Round
from app.services.fantasy.close_round import (
    RoundNotFoundError,
    RoundNotReadyError,
    close_round,
)
from app.services.fantasy.rules import rules_as_dict

router = APIRouter()

CLOSED_ROUND_ERROR = "Тур уже закрыт, очки по нему начислены. Менять его нельзя."


@router.get("/api/tournaments/{tournament_id}/rounds", tags=["Туры"])
async def list_rounds(
    tournament_id: int, db: AsyncSession = Depends(get_db)
) -> list[Round]:
    """Туры турнира по номеру."""
    await get_tournament_or_404(db=db, tournament_id=tournament_id)
    rounds = await db.scalars(
        select(models.Round)
        .where(models.Round.tournament_id == tournament_id)
        .order_by(models.Round.number)
    )
    return [Round.model_validate(round_) for round_ in rounds]


@router.post(
    "/api/tournaments/{tournament_id}/rounds",
    tags=["Туры"],
    status_code=status.HTTP_201_CREATED,
)
async def create_round(
    tournament_id: int,
    body: RoundCreate,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_role(UserRole.ADMIN)),
) -> Round:
    """Создаёт тур. Номер уже занят в этом турнире — 409."""
    await get_tournament_or_404(db=db, tournament_id=tournament_id)
    await _check_number_free(db=db, tournament_id=tournament_id, number=body.number)
    round_ = models.Round(tournament_id=tournament_id, **body.model_dump())
    db.add(round_)
    await commit_or_409(db=db, detail=_number_taken(body.number))
    # Дедлайн отдаём так, как его вернёт база (в UTC), а не в поясе из
    # запроса: тогда POST и последующий GET отвечают одинаково.
    await db.refresh(round_)
    return Round.model_validate(round_)


@router.patch("/api/rounds/{round_id}", tags=["Туры"])
async def update_round(
    round_id: int,
    body: RoundUpdate,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_role(UserRole.ADMIN)),
) -> Round:
    """Меняет номер, название или дедлайн открытого тура."""
    round_ = await _open_round_or_error(db=db, round_id=round_id)
    changes = body.changes()
    if "number" in changes and changes["number"] != round_.number:
        await _check_number_free(
            db=db, tournament_id=round_.tournament_id, number=changes["number"]
        )
    for field, value in changes.items():
        setattr(round_, field, value)
    await commit_or_409(db=db, detail=_number_taken(round_.number))
    return Round.model_validate(round_)


@router.delete(
    "/api/rounds/{round_id}", tags=["Туры"], status_code=status.HTTP_204_NO_CONTENT
)
async def delete_round(
    round_id: int,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_role(UserRole.ADMIN)),
) -> Response:
    """Удаляет открытый тур. Матчи тура остаются в календаре, просто без тура."""
    round_ = await _open_round_or_error(db=db, round_id=round_id)
    await db.delete(round_)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


async def _open_round_or_error(*, db: AsyncSession, round_id: int) -> models.Round:
    # FOR UPDATE: пока идёт правка, тур нельзя закрыть, и наоборот —
    # закрытие держит ту же блокировку (см. close_round).
    round_ = await db.scalar(
        select(models.Round)
        .where(models.Round.id == round_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if round_ is None:
        raise HTTPException(status_code=404, detail="Тур не найден")
    if round_.closed_at is not None:
        raise HTTPException(status_code=409, detail=CLOSED_ROUND_ERROR)
    return round_


async def _check_number_free(
    *, db: AsyncSession, tournament_id: int, number: int
) -> None:
    taken = await db.scalar(
        select(models.Round.id).where(
            models.Round.tournament_id == tournament_id,
            models.Round.number == number,
        )
    )
    if taken is not None:
        raise HTTPException(status_code=409, detail=_number_taken(number))


def _number_taken(number: int) -> str:
    return f"Тур с номером {number} в турнире уже есть"


@router.post("/api/rounds/{round_id}/close", tags=["Туры"])
async def close_round_endpoint(
    round_id: int,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_role(UserRole.ADMIN)),
) -> Round:
    """Закрывает тур и начисляет фэнтези-очки. Только для администратора.

    Повторное закрытие отвечает 200 и тем же туром, очки не пересчитываются.
    Если в туре есть незавершённые матчи — 409.
    """
    try:
        closed = await close_round(db=db, round_id=round_id)
    except RoundNotFoundError:
        raise HTTPException(status_code=404, detail="Тур не найден")
    except RoundNotReadyError as error:
        raise HTTPException(status_code=409, detail=str(error))
    return Round.model_validate(closed)


@router.get("/api/fantasy/rules", tags=["Фэнтези"])
async def get_fantasy_rules() -> FantasyRules:
    """Правила фэнтези-лиги: размер состава, бюджет и очки за события."""
    return FantasyRules.model_validate(rules_as_dict())
