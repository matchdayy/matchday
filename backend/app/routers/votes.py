"""Голосование за лучшего игрока матча.

Когда голосование открыто и кто победил, решает app/services/votes.py.
Ручки достают голоса и игроков из базы и проверяют, можно ли голосовать.
"""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app import models
from app.auth import get_current_user, get_optional_user
from app.database import get_db
from app.schemas.votes import VoteInput, VoteResults
from app.services.match_clock import STATUS_CHANGES
from app.services.votes import is_voting_open, summarize_votes, voting_closes_at

router = APIRouter(prefix="/api/matches/{match_id}/votes", tags=["Голосование"])

ALREADY_VOTED = "Вы уже проголосовали в этом матче"


async def get_match_or_404(*, db: AsyncSession, match_id: int) -> models.Match:
    match = await db.scalar(
        select(models.Match).where(models.Match.id == match_id).options(STATUS_CHANGES)
    )
    if match is None:
        raise HTTPException(status_code=404, detail="Матч не найден")
    return match


async def build_results(
    *, db: AsyncSession, match: models.Match, user: models.User | None
) -> VoteResults:
    votes = list(
        await db.scalars(
            select(models.MvpVote).where(models.MvpVote.match_id == match.id)
        )
    )
    voted_player_ids = [vote.player_id for vote in votes]
    players = await db.scalars(
        select(models.Player).where(models.Player.id.in_(set(voted_player_ids)))
    )
    summary = summarize_votes(
        voted_player_ids=voted_player_ids,
        players={player.id: player for player in players},
        closes_at=voting_closes_at(status=match.status, changes=match.status_changes),
        now=datetime.now(tz=UTC),
    )
    my_vote = next(
        (vote for vote in votes if user is not None and vote.user_id == user.id), None
    )
    return VoteResults.from_summary(
        match_id=match.id,
        summary=summary,
        my_vote_player_id=my_vote.player_id if my_vote else None,
    )


@router.get("")
async def get_votes(
    match_id: int,
    db: AsyncSession = Depends(get_db),
    user: models.User | None = Depends(get_optional_user),
) -> VoteResults:
    """Итоги голосования. Вошедшему показываем ещё и его голос."""
    match = await get_match_or_404(db=db, match_id=match_id)
    return await build_results(db=db, match=match, user=user)


async def check_can_vote(
    *, db: AsyncSession, match: models.Match, user: models.User
) -> None:
    """Можно ли голосовать в этом матче. Нельзя — HTTPException 409."""
    if match.status != models.MatchStatus.FINISHED:
        raise HTTPException(
            status_code=409, detail="Голосовать можно только после завершения матча"
        )
    closes_at = voting_closes_at(status=match.status, changes=match.status_changes)
    if not is_voting_open(closes_at=closes_at, now=datetime.now(tz=UTC)):
        raise HTTPException(
            status_code=409,
            detail="Голосование закрыто: прошло больше суток после матча",
        )
    already_voted = await db.scalar(
        select(models.MvpVote.id).where(
            models.MvpVote.match_id == match.id, models.MvpVote.user_id == user.id
        )
    )
    if already_voted is not None:
        raise HTTPException(status_code=409, detail=ALREADY_VOTED)


@router.post("", status_code=status.HTTP_201_CREATED)
async def vote(
    match_id: int,
    body: VoteInput,
    db: AsyncSession = Depends(get_db),
    user: models.User = Depends(get_current_user),
) -> VoteResults:
    """Голос за лучшего игрока: один на матч, только за игрока одной из команд."""
    match = await get_match_or_404(db=db, match_id=match_id)
    await check_can_vote(db=db, match=match, user=user)
    player = await db.get(models.Player, body.player_id)
    if player is None or player.team_id not in (match.home_team_id, match.away_team_id):
        raise HTTPException(status_code=422, detail="Этот игрок не играл в матче")
    db.add(models.MvpVote(match_id=match.id, user_id=user.id, player_id=player.id))
    try:
        await db.commit()
    except IntegrityError:
        # Два одновременных голоса одного пользователя: проверку прошли оба,
        # уникальность в базе пропустила только первый.
        raise HTTPException(status_code=409, detail=ALREADY_VOTED)
    return await build_results(db=db, match=match, user=user)
