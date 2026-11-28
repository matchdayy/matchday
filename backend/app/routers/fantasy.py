"""Ручки фэнтези-лиги: игроки, своя команда, состав на тур, лиги, рейтинг, журнал.

Правила, проверка состава и рейтинг живут в app/services/fantasy. Ручки
только загружают данные из базы, вызывают готовые функции и собирают
ответ. Очки здесь не считаются: они попадают в журнал при закрытии тура
(POST /api/rounds/{id}/close), а рейтинг складывается из журнала.
"""

import secrets
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app import models
from app.auth import get_current_user
from app.database import get_db
from app.models import User, fantasy_league_members
from app.routers.tournaments import get_tournament_or_404
from app.schemas.fantasy import (
    FantasyLeague,
    FantasyPlayer,
    FantasyTeam,
    FantasyTeamCreate,
    LeagueCreate,
    LeagueJoin,
    Lineup,
    LineupUpdate,
    PointsEntry,
    RatingRow,
)
from app.services.fantasy.lineup import (
    LineupCandidate,
    LineupErrorKind,
    validate_lineup,
)
from app.services.fantasy.rating import RatingEntry, build_rating

router = APIRouter(tags=["Фэнтези"])

# Без похожих друг на друга символов (0 и O, 1 и I): код диктуют вслух
# и переписывают с экрана.
INVITE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
INVITE_LENGTH = 8
NO_TEAM_ERROR = "Сначала создайте фэнтези-команду в этом турнире"

PLAYER_WITH_TEAM = selectinload(models.Player.team)
TEAM_WITH_OWNER = selectinload(models.FantasyTeam.user)


# ---------- Игроки и своя команда ----------


@router.get("/api/tournaments/{tournament_id}/fantasy/players")
async def list_fantasy_players(
    tournament_id: int, db: AsyncSession = Depends(get_db)
) -> list[FantasyPlayer]:
    """Игроки турнира с ценой: по команде, затем по имени."""
    await get_tournament_or_404(db=db, tournament_id=tournament_id)
    players = await db.scalars(
        select(models.Player)
        .join(models.Team)
        .where(models.Team.tournament_id == tournament_id)
        .order_by(models.Team.name, models.Player.full_name, models.Player.id)
        .options(PLAYER_WITH_TEAM)
    )
    return [FantasyPlayer.from_model(player) for player in players]


@router.get("/api/tournaments/{tournament_id}/fantasy/my-team")
async def get_my_team(
    tournament_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> FantasyTeam:
    """Своя фэнтези-команда в турнире. Ещё не создана — 404."""
    await get_tournament_or_404(db=db, tournament_id=tournament_id)
    team = await _my_team_or_404(db=db, user=user, tournament_id=tournament_id)
    return FantasyTeam.from_model(team)


@router.post(
    "/api/tournaments/{tournament_id}/fantasy/my-team",
    status_code=status.HTTP_201_CREATED,
)
async def create_my_team(
    tournament_id: int,
    body: FantasyTeamCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> FantasyTeam:
    """Создаёт свою фэнтези-команду. В турнире она у пользователя одна."""
    await get_tournament_or_404(db=db, tournament_id=tournament_id)
    already_exists = HTTPException(
        status_code=409, detail="У вас уже есть фэнтези-команда в этом турнире"
    )
    if await _my_team(db=db, user=user, tournament_id=tournament_id):
        raise already_exists
    team = models.FantasyTeam(user=user, tournament_id=tournament_id, name=body.name)
    db.add(team)
    try:
        await db.commit()
    except IntegrityError:
        # Два одновременных запроса: второй упирается в уникальность в базе.
        await db.rollback()
        raise already_exists
    return FantasyTeam.from_model(team)


# ---------- Состав на тур ----------


@router.get("/api/rounds/{round_id}/fantasy/my-lineup")
async def get_my_lineup(
    round_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Lineup:
    """Свой состав на тур. Состава на этот тур нет — 404.

    Если состав на тур не прислан, при закрытии тура возьмётся последний
    состав из прошлых туров. Подставлять его здесь не нужно: фронтенд
    сам решает, предложить ли его как черновик.
    """
    round_ = await _round_or_404(db=db, round_id=round_id)
    team = await _my_team(db=db, user=user, tournament_id=round_.tournament_id)
    lineup = None
    if team is not None:
        lineup = await _load_lineup(db=db, fantasy_team_id=team.id, round_id=round_id)
    if lineup is None:
        raise HTTPException(status_code=404, detail="Состава на этот тур нет")
    return _lineup_response(round_=round_, players=lineup.players)


@router.put("/api/rounds/{round_id}/fantasy/my-lineup")
async def save_my_lineup(
    round_id: int,
    body: LineupUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Lineup:
    """Сохраняет состав на тур целиком.

    Дедлайн прошёл — 409. Состав не по правилам — 422 со всеми ошибками
    сразу, чтобы участник исправил всё за один раз.
    """
    round_ = await _round_or_404(db=db, round_id=round_id)
    team = await _my_team_or_404(db=db, user=user, tournament_id=round_.tournament_id)
    players = await _load_players(db=db, player_ids=body.player_ids)
    check = validate_lineup(
        player_ids=body.player_ids,
        candidates={
            player.id: _candidate(player=player, tournament_id=round_.tournament_id)
            for player in players.values()
        },
        now=datetime.now(tz=UTC),
        deadline=_lineup_deadline(round_),
    )
    if check.kind == LineupErrorKind.DEADLINE_PASSED:
        raise HTTPException(status_code=409, detail=" ".join(check.errors))
    if check.kind == LineupErrorKind.INVALID_LINEUP:
        raise HTTPException(status_code=422, detail=" ".join(check.errors))
    lineup = await _upsert_lineup(db=db, fantasy_team_id=team.id, round_id=round_id)
    lineup.players = [players[player_id] for player_id in body.player_ids]
    await db.commit()
    return _lineup_response(round_=round_, players=lineup.players)


# ---------- Рейтинг и журнал ----------


@router.get("/api/tournaments/{tournament_id}/fantasy/rating")
async def get_tournament_rating(
    tournament_id: int, db: AsyncSession = Depends(get_db)
) -> list[RatingRow]:
    """Общий рейтинг фэнтези-команд турнира по закрытым турам."""
    await get_tournament_or_404(db=db, tournament_id=tournament_id)
    teams = await db.scalars(
        select(models.FantasyTeam)
        .where(models.FantasyTeam.tournament_id == tournament_id)
        .options(TEAM_WITH_OWNER)
    )
    return await _rating(db=db, tournament_id=tournament_id, teams=list(teams))


@router.get("/api/fantasy/leagues/{league_id}/rating")
async def get_league_rating(
    league_id: int, db: AsyncSession = Depends(get_db)
) -> list[RatingRow]:
    """Рейтинг лиги: только её участники, места с первого."""
    league = await db.scalar(
        select(models.FantasyLeague)
        .where(models.FantasyLeague.id == league_id)
        .options(selectinload(models.FantasyLeague.members).options(TEAM_WITH_OWNER))
    )
    if league is None:
        raise HTTPException(status_code=404, detail="Лига не найдена")
    return await _rating(
        db=db, tournament_id=league.tournament_id, teams=list(league.members)
    )


@router.get("/api/fantasy/teams/{fantasy_team_id}/points")
async def get_points_journal(
    fantasy_team_id: int,
    round_id: int | None = None,
    db: AsyncSession = Depends(get_db),
) -> list[PointsEntry]:
    """Журнал начислений фэнтези-команды. Без round_id — за все туры."""
    if await db.get(models.FantasyTeam, fantasy_team_id) is None:
        raise HTTPException(status_code=404, detail="Фэнтези-команда не найдена")
    query = (
        select(models.FantasyPointsEntry)
        .join(models.Round)
        .where(models.FantasyPointsEntry.fantasy_team_id == fantasy_team_id)
        .order_by(models.Round.number, models.FantasyPointsEntry.id)
        .options(selectinload(models.FantasyPointsEntry.player))
    )
    if round_id is not None:
        query = query.where(models.FantasyPointsEntry.round_id == round_id)
    entries = await db.scalars(query)
    return [PointsEntry.model_validate(entry) for entry in entries]


# ---------- Лиги ----------


@router.get("/api/tournaments/{tournament_id}/fantasy/my-leagues")
async def list_my_leagues(
    tournament_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[FantasyLeague]:
    """Лиги турнира, в которых состоит своя фэнтези-команда."""
    await get_tournament_or_404(db=db, tournament_id=tournament_id)
    team = await _my_team(db=db, user=user, tournament_id=tournament_id)
    if team is None:
        return []
    leagues = list(
        await db.scalars(
            select(models.FantasyLeague)
            .join(fantasy_league_members)
            .where(fantasy_league_members.c.fantasy_team_id == team.id)
            .order_by(models.FantasyLeague.id)
        )
    )
    counts = await _members_counts(db=db, league_ids=[league.id for league in leagues])
    return [
        _member_league(league=league, members_count=counts[league.id])
        for league in leagues
    ]


@router.post(
    "/api/tournaments/{tournament_id}/fantasy/leagues",
    status_code=status.HTTP_201_CREATED,
)
async def create_league(
    tournament_id: int,
    body: LeagueCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> FantasyLeague:
    """Создаёт частную лигу. Создатель сразу в ней состоит."""
    await get_tournament_or_404(db=db, tournament_id=tournament_id)
    team = await _my_team_or_404(db=db, user=user, tournament_id=tournament_id)
    league = models.FantasyLeague(
        tournament_id=tournament_id,
        name=body.name,
        invite_code=await _free_invite_code(db=db),
        owner_user_id=user.id,
        members=[team],
    )
    db.add(league)
    await db.commit()
    return _member_league(league=league, members_count=1)


@router.post("/api/fantasy/leagues/join")
async def join_league(
    body: LeagueJoin,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> FantasyLeague:
    """Вступает в лигу по коду. Повторное вступление ничего не меняет."""
    league = await db.scalar(
        select(models.FantasyLeague).where(
            models.FantasyLeague.invite_code == body.invite_code
        )
    )
    if league is None:
        raise HTTPException(status_code=404, detail="Лиги с таким кодом нет")
    team = await _my_team(db=db, user=user, tournament_id=league.tournament_id)
    if team is None:
        raise HTTPException(
            status_code=404,
            detail="Сначала создайте фэнтези-команду в турнире этой лиги",
        )
    await db.execute(
        insert(fantasy_league_members)
        .values(league_id=league.id, fantasy_team_id=team.id)
        .on_conflict_do_nothing()
    )
    await db.commit()
    counts = await _members_counts(db=db, league_ids=[league.id])
    return _member_league(league=league, members_count=counts[league.id])


# ---------- Загрузка из базы ----------


async def _round_or_404(*, db: AsyncSession, round_id: int) -> models.Round:
    round_ = await db.get(models.Round, round_id)
    if round_ is None:
        raise HTTPException(status_code=404, detail="Тур не найден")
    return round_


async def _my_team(
    *, db: AsyncSession, user: User, tournament_id: int
) -> models.FantasyTeam | None:
    return await db.scalar(
        select(models.FantasyTeam)
        .where(
            models.FantasyTeam.user_id == user.id,
            models.FantasyTeam.tournament_id == tournament_id,
        )
        .options(TEAM_WITH_OWNER)
    )


async def _my_team_or_404(
    *, db: AsyncSession, user: User, tournament_id: int
) -> models.FantasyTeam:
    team = await _my_team(db=db, user=user, tournament_id=tournament_id)
    if team is None:
        raise HTTPException(status_code=404, detail=NO_TEAM_ERROR)
    return team


async def _load_players(
    *, db: AsyncSession, player_ids: list[int]
) -> dict[int, models.Player]:
    players = await db.scalars(
        select(models.Player)
        .where(models.Player.id.in_(player_ids))
        .options(PLAYER_WITH_TEAM)
    )
    return {player.id: player for player in players}


async def _load_lineup(
    *, db: AsyncSession, fantasy_team_id: int, round_id: int
) -> models.FantasyLineup | None:
    return await db.scalar(
        select(models.FantasyLineup)
        .where(
            models.FantasyLineup.fantasy_team_id == fantasy_team_id,
            models.FantasyLineup.round_id == round_id,
        )
        .options(selectinload(models.FantasyLineup.players).options(PLAYER_WITH_TEAM))
    )


async def _upsert_lineup(
    *, db: AsyncSession, fantasy_team_id: int, round_id: int
) -> models.FantasyLineup:
    # ON CONFLICT DO NOTHING: два одновременных сохранения не упадут
    # на уникальности (команда, тур), а оба запишут состав в одну строку.
    await db.execute(
        insert(models.FantasyLineup)
        .values(fantasy_team_id=fantasy_team_id, round_id=round_id)
        .on_conflict_do_nothing(index_elements=["fantasy_team_id", "round_id"])
    )
    lineup = await _load_lineup(
        db=db, fantasy_team_id=fantasy_team_id, round_id=round_id
    )
    if lineup is None:
        raise RuntimeError("Состав пропал сразу после вставки")
    return lineup


async def _rating(
    *, db: AsyncSession, tournament_id: int, teams: list[models.FantasyTeam]
) -> list[RatingRow]:
    """Рейтинг по журналу закрытых туров турнира для переданных команд."""
    sums = await db.execute(
        select(
            models.FantasyPointsEntry.fantasy_team_id,
            models.FantasyPointsEntry.round_id,
            func.sum(models.FantasyPointsEntry.points),
        )
        .join(models.Round)
        .where(models.Round.tournament_id == tournament_id)
        .group_by(
            models.FantasyPointsEntry.fantasy_team_id,
            models.FantasyPointsEntry.round_id,
        )
    )
    by_id = {team.id: team for team in teams}
    rows = build_rating(
        team_ids=by_id.keys(),
        entries=[
            RatingEntry(fantasy_team_id=team_id, round_id=round_id, points=points)
            for team_id, round_id, points in sums
        ],
        last_round_id=await _last_closed_round_id(db=db, tournament_id=tournament_id),
    )
    return [
        RatingRow(
            position=row.position,
            fantasy_team=FantasyTeam.from_model(by_id[row.fantasy_team_id]),
            points=row.points,
            last_round_points=row.last_round_points,
        )
        for row in rows
    ]


async def _last_closed_round_id(*, db: AsyncSession, tournament_id: int) -> int | None:
    # «Последний» — с наибольшим номером, а не закрытый позже всех:
    # тур, закрытый с опозданием, не должен считаться текущей формой.
    return await db.scalar(
        select(models.Round.id)
        .where(
            models.Round.tournament_id == tournament_id,
            models.Round.closed_at.is_not(None),
        )
        .order_by(models.Round.number.desc())
        .limit(1)
    )


async def _members_counts(*, db: AsyncSession, league_ids: list[int]) -> dict[int, int]:
    rows = await db.execute(
        select(fantasy_league_members.c.league_id, func.count())
        .where(fantasy_league_members.c.league_id.in_(league_ids))
        .group_by(fantasy_league_members.c.league_id)
    )
    counts = {league_id: 0 for league_id in league_ids}
    counts.update({league_id: count for league_id, count in rows})
    return counts


async def _free_invite_code(*, db: AsyncSession) -> str:
    """Случайный код, которого ещё нет ни у одной лиги."""
    # Вариантов 32^8 ≈ 10^12, совпадение почти невозможно, но проверить
    # дешевле, чем потом разбираться, почему лига не создалась.
    for _ in range(5):
        code = "".join(secrets.choice(INVITE_ALPHABET) for _ in range(INVITE_LENGTH))
        taken = await db.scalar(
            select(models.FantasyLeague.id).where(
                models.FantasyLeague.invite_code == code
            )
        )
        if taken is None:
            return code
    raise RuntimeError("Не удалось подобрать свободный код приглашения")


# ---------- Сборка ответов ----------


def _candidate(*, player: models.Player, tournament_id: int) -> LineupCandidate:
    return LineupCandidate(
        id=player.id,
        full_name=player.full_name,
        team_id=player.team_id,
        team_name=player.team.name,
        price=player.fantasy_price,
        in_tournament=player.team.tournament_id == tournament_id,
    )


def _lineup_deadline(round_: models.Round) -> datetime:
    """Когда состав перестаёт меняться: дедлайн или закрытие тура, что раньше."""
    if round_.closed_at is not None and round_.closed_at < round_.deadline:
        return round_.closed_at
    return round_.deadline


def _lineup_response(*, round_: models.Round, players: list[models.Player]) -> Lineup:
    ordered = sorted(players, key=lambda player: player.id)
    return Lineup(
        round_id=round_.id,
        players=[FantasyPlayer.from_model(player) for player in ordered],
        total_price=sum(player.fantasy_price for player in ordered),
        locked=datetime.now(tz=UTC) >= _lineup_deadline(round_),
    )


def _member_league(
    *, league: models.FantasyLeague, members_count: int
) -> FantasyLeague:
    """Лига глазами участника: только ему виден код приглашения.

    Все ручки, отдающие лигу, отвечают её участнику (свои лиги, только
    что созданная, только что вступил), поэтому код здесь есть всегда.
    Если появится ручка, которая показывает лигу постороннему, ей нужно
    отдавать invite_code=None.
    """
    return FantasyLeague(
        id=league.id,
        name=league.name,
        tournament_id=league.tournament_id,
        invite_code=league.invite_code,
        members_count=members_count,
    )
