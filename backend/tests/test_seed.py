"""Загрузка фикстур: демо-турнир, повторный запуск, --reset, туры и цены.

Тесты грузят фикстуры под уникальным названием турнира и уникальными
почтами, чтобы не задеть демо-данные, если тесты запустили на рабочей базе.
"""

import asyncio
import copy
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.orm import selectinload

from app import models
from app.models import MatchStatus, UserRole
from app.seed import (
    DEFAULT_FIXTURE,
    SeedError,
    SeedReport,
    fantasy_price,
    load_fixture,
    read_fixture,
)
from app.services.match_clock import match_clock
from app.services.score import match_score
from tests.conftest import session_maker

PASSWORD = "test-demo-password"
NOW = datetime(2026, 11, 28, 12, 0, tzinfo=UTC)


def unique_demo() -> dict[str, Any]:
    """demo.json с уникальным названием турнира и почтами пользователей."""
    fixture = read_fixture(DEFAULT_FIXTURE)
    run_id = uuid.uuid4().hex[:8]
    fixture["tournament"]["name"] = f"Демо {run_id}"
    for user in fixture["users"]:
        user["email"] = user["email"].replace("@", f"-{run_id}@")
    return fixture


def small_fixture() -> dict[str, Any]:
    """Сыгранный турнир без туров и цен, как настоящий: даты не сдвигаются."""
    return {
        "tournament": {
            "name": f"Маленький кубок {uuid.uuid4().hex[:8]}",
            "sport": "football",
            "start_date": "2026-10-05",
            "end_date": "2026-10-20",
        },
        "teams": [
            {
                "name": "Северные",
                "players": [
                    {"full_name": "Лев Туманов", "position": "FWD", "number": 9},
                    {"full_name": "Глеб Озёров", "position": "GK", "number": 1},
                ],
            },
            {
                "name": "Южные",
                "players": [
                    {"full_name": "Марк Ветров", "position": "DEF", "number": 4},
                    {"full_name": "Ян Полянский", "fantasy_price": 15},
                ],
            },
        ],
        "matches": [
            {
                "home": "Северные",
                "away": "Южные",
                "starts_at": "2026-10-05T15:00:00Z",
                "status": "finished",
                "events": [
                    {"minute": 10, "type": "goal", "player": "Лев Туманов"},
                    {
                        "minute": 30,
                        "type": "goal",
                        "player": "Марк Ветров",
                        "own_goal": True,
                    },
                    {"minute": 80, "type": "goal", "player": "Ян Полянский"},
                ],
            },
            {
                "home": "Южные",
                "away": "Северные",
                "starts_at": "2026-10-07T15:00:00Z",
                "status": "finished",
                "events": [],
            },
            {
                "home": "Северные",
                "away": "Южные",
                "starts_at": "2026-10-14T15:00:00Z",
                "status": "finished",
                "events": [],
            },
        ],
    }


def load(fixture: dict[str, Any], **options: Any) -> SeedReport:
    async def run() -> SeedReport:
        async with session_maker() as db:
            return await load_fixture(
                db,
                fixture=fixture,
                reset=options.get("reset", False),
                demo_password=options.get("demo_password"),
                now=NOW,
            )

    return asyncio.run(run())


async def _tournament(name: str) -> models.Tournament | None:
    async with session_maker() as db:
        return await db.scalar(
            select(models.Tournament)
            .where(models.Tournament.name == name)
            .options(
                selectinload(models.Tournament.rounds),
                selectinload(models.Tournament.matches).selectinload(
                    models.Match.status_changes
                ),
                selectinload(models.Tournament.matches)
                .selectinload(models.Match.events)
                .selectinload(models.MatchEvent.player),
                selectinload(models.Tournament.teams).selectinload(models.Team.players),
            )
        )


def stored_tournament(name: str) -> models.Tournament | None:
    return asyncio.run(_tournament(name))


def count_tournaments(name: str) -> int:
    async def run() -> int:
        async with session_maker() as db:
            return await db.scalar(
                select(func.count())
                .select_from(models.Tournament)
                .where(models.Tournament.name == name)
            )

    return asyncio.run(run())


def users_by_email(emails: list[str]) -> dict[str, models.User]:
    async def run() -> dict[str, models.User]:
        async with session_maker() as db:
            users = await db.scalars(
                select(models.User).where(models.User.email.in_(emails))
            )
            return {user.email: user for user in users}

    return asyncio.run(run())


@pytest.fixture
def cleanup():
    """Удаляет после теста турниры и пользователей, которые тест загрузил."""
    fixtures: list[dict[str, Any]] = []
    yield fixtures
    asyncio.run(_cleanup(fixtures))


async def _cleanup(fixtures: list[dict[str, Any]]) -> None:
    async with session_maker() as db:
        for fixture in fixtures:
            await db.execute(
                delete(models.Tournament).where(
                    models.Tournament.name == fixture["tournament"]["name"]
                )
            )
            emails = [user["email"] for user in fixture.get("users", [])]
            await db.execute(delete(models.User).where(models.User.email.in_(emails)))
        await db.commit()


def test_demo_loads_with_expected_totals(cleanup):
    fixture = unique_demo()
    cleanup.append(fixture)

    report = load(fixture, demo_password=PASSWORD)

    assert report.loaded
    assert (report.teams, report.players, report.matches) == (4, 40, 6)
    assert (report.events, report.rounds) == (12, 3)
    assert len(report.users_created) == 3


def test_demo_dates_are_shifted_around_now(cleanup):
    fixture = unique_demo()
    cleanup.append(fixture)

    load(fixture)

    tournament = stored_tournament(fixture["tournament"]["name"])
    live = next(m for m in tournament.matches if m.status == MatchStatus.LIVE)
    clock = match_clock(status=live.status, changes=live.status_changes, now=NOW)
    assert clock.minute == 36
    assert tournament.start_date <= NOW.date() <= tournament.end_date
    deadlines = [round_.deadline for round_ in tournament.rounds]
    assert deadlines[0] < NOW < deadlines[-1]
    assert all(round_.closed_at is None for round_ in tournament.rounds)


def test_demo_finished_match_has_full_clock_and_score(cleanup):
    fixture = unique_demo()
    cleanup.append(fixture)

    load(fixture)

    tournament = stored_tournament(fixture["tournament"]["name"])
    first = min(tournament.matches, key=lambda m: m.starts_at)
    clock = match_clock(status=first.status, changes=first.status_changes, now=NOW)
    assert clock.elapsed_seconds == 90 * 60
    assert match_score(match=first).home == 2
    assert match_score(match=first).away == 0


def test_second_load_does_not_duplicate(cleanup):
    fixture = unique_demo()
    cleanup.append(fixture)
    load(fixture, demo_password=PASSWORD)

    report = load(fixture, demo_password=PASSWORD)

    assert not report.loaded
    assert count_tournaments(fixture["tournament"]["name"]) == 1
    assert len(report.users_existing) == 3
    assert report.users_created == []


def test_reset_reloads_tournament(cleanup):
    fixture = unique_demo()
    cleanup.append(fixture)
    load(fixture)
    old_id = stored_tournament(fixture["tournament"]["name"]).id

    report = load(fixture, reset=True)

    assert report.loaded
    assert count_tournaments(fixture["tournament"]["name"]) == 1
    assert stored_tournament(fixture["tournament"]["name"]).id != old_id


def test_users_not_created_without_password(cleanup):
    fixture = unique_demo()
    cleanup.append(fixture)

    report = load(fixture, demo_password=None)

    emails = [user["email"] for user in fixture["users"]]
    assert users_by_email(emails) == {}
    assert "APP_DEMO_PASSWORD" in report.users_skipped_reason


def test_users_get_roles_and_hashed_password(cleanup):
    fixture = unique_demo()
    cleanup.append(fixture)

    load(fixture, demo_password=PASSWORD)

    users = users_by_email([user["email"] for user in fixture["users"]])
    roles = {user.role for user in users.values()}
    assert roles == {UserRole.VIEWER, UserRole.OPERATOR, UserRole.ADMIN}
    assert all(PASSWORD not in user.password_hash for user in users.values())


def test_short_demo_password_is_rejected(cleanup):
    fixture = unique_demo()
    cleanup.append(fixture)

    with pytest.raises(SeedError, match="короче"):
        load(fixture, demo_password="short")

    assert count_tournaments(fixture["tournament"]["name"]) == 0


def test_own_goal_counts_for_opponent(cleanup):
    fixture = small_fixture()
    cleanup.append(fixture)

    load(fixture)

    tournament = stored_tournament(fixture["tournament"]["name"])
    first = min(tournament.matches, key=lambda m: m.starts_at)
    score = match_score(match=first)
    assert (score.home, score.away) == (2, 1)


def test_rounds_by_week_when_fixture_has_none(cleanup):
    fixture = small_fixture()
    cleanup.append(fixture)

    load(fixture)

    tournament = stored_tournament(fixture["tournament"]["name"])
    assert [round_.title for round_ in tournament.rounds] == ["Тур 1", "Тур 2"]
    first_round = tournament.rounds[0]
    in_first_round = [m for m in tournament.matches if m.round_id == first_round.id]
    assert len(in_first_round) == 2
    assert first_round.deadline == datetime(2026, 10, 5, 14, 0, tzinfo=UTC)


def test_real_dates_are_not_shifted(cleanup):
    fixture = small_fixture()
    cleanup.append(fixture)

    load(fixture)

    tournament = stored_tournament(fixture["tournament"]["name"])
    first = min(tournament.matches, key=lambda m: m.starts_at)
    assert first.starts_at == datetime(2026, 10, 5, 15, 0, tzinfo=UTC)
    assert str(tournament.start_date) == "2026-10-05"


def test_fantasy_prices_from_fixture_and_stats(cleanup):
    fixture = small_fixture()
    cleanup.append(fixture)

    load(fixture)

    tournament = stored_tournament(fixture["tournament"]["name"])
    prices = {
        player.full_name: player.fantasy_price
        for team in tournament.teams
        for player in team.players
    }
    assert prices == {
        "Лев Туманов": 12,
        "Глеб Озёров": 6,
        "Марк Ветров": 7,
        "Ян Полянский": 15,
    }


def test_demo_budget_actually_limits_squad(cleanup):
    """В демо-данных пять самых дорогих игроков не влезают в лимит фэнтези.

    Иначе лимит стоимости на демо ничего не решает и подсказка
    «не влезает по стоимости» никогда не появляется.
    """
    fixture = unique_demo()
    cleanup.append(fixture)

    load(fixture)

    tournament = stored_tournament(fixture["tournament"]["name"])
    prices = sorted(
        (player.fantasy_price for team in tournament.teams for player in team.players),
        reverse=True,
    )
    assert sum(prices[:5]) > 50
    assert sum(prices[-5:]) <= 50


def test_unknown_player_stops_load_and_leaves_nothing(cleanup):
    fixture = small_fixture()
    cleanup.append(fixture)
    fixture["matches"][0]["events"][0]["player"] = "Никто Никтоев"

    with pytest.raises(SeedError, match="«Никто Никтоев» не найден в матче"):
        load(fixture)

    assert count_tournaments(fixture["tournament"]["name"]) == 0


def test_player_from_other_match_is_not_found(cleanup):
    fixture = small_fixture()
    fixture["teams"].append(
        {"name": "Западные", "players": [{"full_name": "Ефим Дальний"}]}
    )
    cleanup.append(fixture)
    fixture["matches"][0]["events"][0]["player"] = "Ефим Дальний"

    with pytest.raises(SeedError, match="Северные — Южные"):
        load(fixture)


def test_own_goal_with_assist_is_rejected():
    fixture = copy.deepcopy(small_fixture())
    fixture["matches"][0]["events"][1]["assist"] = "Ян Полянский"

    with pytest.raises(SeedError, match="Автогол"):
        load(fixture)


def test_fantasy_price_is_clamped():
    assert fantasy_price(position="нападающий", goals=20, assists=0) == 20
    assert fantasy_price(position=None, goals=0, assists=0) == 8
    assert fantasy_price(position="GK", goals=0, assists=1) == 7
    assert fantasy_price(position="MF", goals=1, assists=0) == 11


def test_live_shift_needs_live_match():
    fixture = small_fixture()
    fixture["shift_dates_to_now"] = True

    with pytest.raises(SeedError, match="нет идущего матча"):
        load(fixture)


def test_now_shift_keeps_matches_inside_tournament_dates(cleanup):
    fixture = unique_demo()
    cleanup.append(fixture)

    load(fixture)

    tournament = stored_tournament(fixture["tournament"]["name"])
    dates = [match.starts_at.date() for match in tournament.matches]
    assert tournament.start_date <= min(dates)
    assert max(dates) <= tournament.end_date
    assert max(dates) - min(dates) == timedelta(days=35)
