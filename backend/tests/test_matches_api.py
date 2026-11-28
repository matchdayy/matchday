"""Ручки матча и ленты событий: /api/matches и /api/events.

База настоящая, как в остальных тестах ручек. Фикстура match_day кладёт
в базу турнир с тремя матчами и удаляет его после теста.
"""

import asyncio
import uuid
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app import models
from app.auth import create_access_token
from app.config import settings
from app.models import MatchEventType, MatchStatus, UserRole
from app.services.tournament_status import today_utc
from tests.conftest import _delete_tournament, session_maker

TEST_SECRET = "test-secret-only-for-pytest-0123456789"
MISSING_ID = 999_999_999


@pytest.fixture(autouse=True)
def secret_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """Свой ключ, чтобы тесты не зависели от APP_SECRET_KEY на машине."""
    monkeypatch.setattr(settings, "secret_key", TEST_SECRET)


def bearer(user: models.User) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(user_id=user.id)}"}


@dataclass
class MatchDay:
    """Турнир, который положила в базу фикстура match_day."""

    tournament: models.Tournament
    round: models.Round
    teams: dict[str, models.Team] = field(default_factory=dict)
    """Команды по названию."""
    players: dict[str, models.Player] = field(default_factory=dict)
    """Игроки по фамилии."""
    matches: dict[str, models.Match] = field(default_factory=dict)
    """Матчи по статусу: scheduled, live, finished."""
    goal_id: int = 0
    """Гол Орлова с передачей Белова в завершённом матче."""


@pytest.fixture
def match_day() -> Iterator[MatchDay]:
    """Три команды и три матча Альфа — Бета. Удаляется после теста.

    Альфа: Орлов (9), Белов (8). Бета: Зайцев (1), Котов (без номера).
    Гамма: Лебедев — в матчах не играет.
    - scheduled: запланирован, в туре 1;
    - live: идёт пять минут, событий нет;
    - finished: завершён 1:0, гол Орлова с передачей Белова на 10-й минуте.
    """
    day = asyncio.run(_create_match_day())
    yield day
    asyncio.run(_delete_tournament(day.tournament.id))


async def _create_match_day() -> MatchDay:
    today = today_utc()
    tournament = models.Tournament(
        name="Кубок матчей",
        sport="football",
        start_date=today - timedelta(days=1),
        end_date=today + timedelta(days=30),
    )
    round_ = models.Round(
        tournament=tournament,
        number=1,
        title="Тур 1",
        deadline=datetime.now(tz=UTC) + timedelta(days=1),
    )
    day = MatchDay(tournament=tournament, round=round_)
    for name in ["Альфа", "Бета", "Гамма"]:
        day.teams[name] = models.Team(tournament=tournament, name=name)
    for surname, team, number in [
        ("Орлов", "Альфа", 9),
        ("Белов", "Альфа", 8),
        ("Зайцев", "Бета", 1),
        ("Котов", "Бета", None),
        ("Лебедев", "Гамма", 7),
    ]:
        day.players[surname] = models.Player(
            team=day.teams[team], full_name=surname, number=number
        )
    async with session_maker() as db:
        db.add_all([tournament, round_, *day.teams.values(), *day.players.values()])
        day.matches = _matches(day)
        db.add_all(day.matches.values())
        await db.commit()
        day.goal_id = day.matches["finished"].events[0].id
    return day


def _matches(day: MatchDay) -> dict[str, models.Match]:
    now = datetime.now(tz=UTC)

    def match(status: MatchStatus, **extra: object) -> models.Match:
        return models.Match(
            tournament=day.tournament,
            home_team=day.teams["Альфа"],
            away_team=day.teams["Бета"],
            starts_at=now.replace(microsecond=0),
            status=status,
            **extra,
        )

    def journal(*changes: tuple[MatchStatus, int]) -> list[models.MatchStatusChange]:
        return [
            models.MatchStatusChange(
                status=status, changed_at=now - timedelta(minutes=minutes_ago)
            )
            for status, minutes_ago in changes
        ]

    live = match(MatchStatus.LIVE, status_changes=journal((MatchStatus.LIVE, 5)))
    finished = match(
        MatchStatus.FINISHED,
        status_changes=journal((MatchStatus.LIVE, 100), (MatchStatus.FINISHED, 10)),
    )
    finished.events = [
        models.MatchEvent(
            type=MatchEventType.GOAL,
            minute=10,
            player=day.players["Орлов"],
            assist_player=day.players["Белов"],
        )
    ]
    return {
        "scheduled": match(MatchStatus.SCHEDULED, round=day.round),
        "live": live,
        "finished": finished,
    }


async def _event_count(match_id: int) -> int:
    async with session_maker() as db:
        return await db.scalar(
            select(func.count())
            .select_from(models.MatchEvent)
            .where(models.MatchEvent.match_id == match_id)
        )


async def _move_journal_back(match_id: int, minutes_ago: list[int]) -> None:
    """Сдвигает уже записанные смены статуса в прошлое, по порядку записи."""
    now = datetime.now(tz=UTC)
    async with session_maker() as db:
        changes = await db.scalars(
            select(models.MatchStatusChange)
            .where(models.MatchStatusChange.match_id == match_id)
            .order_by(models.MatchStatusChange.id)
        )
        for change, minutes in zip(changes, minutes_ago, strict=True):
            change.changed_at = now - timedelta(minutes=minutes)
        await db.commit()


def player_short(player: models.Player) -> dict[str, object]:
    return {
        "id": player.id,
        "full_name": player.full_name,
        "number": player.number,
        "position": None,
    }


def goals_by_team_from_feed(match: dict) -> dict[str, int]:
    """Счёт, посчитанный по ленте ответа: так его увидит фронтенд."""
    home_id, away_id = match["home_team"]["id"], match["away_team"]["id"]
    score = {"home": 0, "away": 0}
    for event in match["events"]:
        if event["type"] != "goal":
            continue
        scorer_is_home = event["team_id"] == home_id
        if event["is_own_goal"]:
            scorer_is_home = not scorer_is_home
        score["home" if scorer_is_home else "away"] += 1
    return score


# ---------- Чтение ----------


def test_get_finished_match(client: TestClient, match_day: MatchDay):
    match = match_day.matches["finished"]
    players = match_day.players

    response = client.get(f"/api/matches/{match.id}")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "finished"
    assert body["score"] == {"home": 1, "away": 0}
    assert body["clock"] == {"elapsed_seconds": 90 * 60, "running": False, "minute": 91}
    assert body["round"] is None
    assert body["tournament"] == {
        "id": match_day.tournament.id,
        "name": "Кубок матчей",
    }
    assert body["home_team"]["name"] == "Альфа"
    # По номеру, игроки без номера — в конце.
    assert [p["full_name"] for p in body["home_players"]] == ["Белов", "Орлов"]
    assert [p["full_name"] for p in body["away_players"]] == ["Зайцев", "Котов"]
    assert body["events"] == [
        {
            "id": match_day.goal_id,
            "minute": 10,
            "type": "goal",
            "team_id": match_day.teams["Альфа"].id,
            "player": player_short(players["Орлов"]),
            "assist": player_short(players["Белов"]),
            "is_own_goal": False,
            "client_id": None,
        }
    ]


def test_scheduled_match_has_round_and_no_score(
    client: TestClient, match_day: MatchDay
):
    response = client.get(f"/api/matches/{match_day.matches['scheduled'].id}")

    assert response.status_code == 200
    body = response.json()
    assert body["score"] is None
    assert body["clock"] is None
    assert body["round"] == {"id": match_day.round.id, "number": 1, "title": "Тур 1"}


def test_list_filters_by_status(client: TestClient, match_day: MatchDay):
    response = client.get("/api/matches", params={"status": "live"})

    assert response.status_code == 200
    items = response.json()
    ids = [item["id"] for item in items]
    assert match_day.matches["live"].id in ids
    assert match_day.matches["scheduled"].id not in ids
    assert {item["status"] for item in items} == {"live"}
    live = next(item for item in items if item["id"] == match_day.matches["live"].id)
    assert live["score"] == {"home": 0, "away": 0}
    assert live["clock"]["running"] is True
    assert live["clock"]["minute"] == 6
    assert "events" not in live
    assert "tournament" not in live


def test_list_without_filter_has_all_statuses(client: TestClient, match_day: MatchDay):
    response = client.get("/api/matches")

    assert response.status_code == 200
    ids = {item["id"] for item in response.json()}
    assert {match.id for match in match_day.matches.values()} <= ids


def test_missing_match_and_event_return_404(
    client: TestClient, users: dict[UserRole, models.User]
):
    headers = bearer(users[UserRole.OPERATOR])
    goal = {"type": "goal", "player_id": 1}

    assert client.get(f"/api/matches/{MISSING_ID}").status_code == 404
    assert (
        client.patch(
            f"/api/matches/{MISSING_ID}/status",
            json={"status": "live"},
            headers=headers,
        ).status_code
        == 404
    )
    assert client.post(
        f"/api/matches/{MISSING_ID}/events", json=goal, headers=headers
    ).json() == {"detail": "Матч не найден"}
    assert (
        client.patch(f"/api/events/{MISSING_ID}", json={}, headers=headers).status_code
        == 404
    )
    response = client.delete(f"/api/events/{MISSING_ID}", headers=headers)
    assert response.status_code == 404
    assert response.json() == {"detail": "Событие не найдено"}


# ---------- Матч целиком ----------


def test_full_match(
    client: TestClient, match_day: MatchDay, users: dict[UserRole, models.User]
):
    """Запланирован → идёт → гол → пауза → идёт → гол → завершён."""
    headers = bearer(users[UserRole.OPERATOR])
    match_id = match_day.matches["scheduled"].id
    players = match_day.players

    def set_status(status: str) -> dict:
        response = client.patch(
            f"/api/matches/{match_id}/status", json={"status": status}, headers=headers
        )
        assert response.status_code == 200, response.json()
        return response.json()

    started = set_status("live")
    assert started["clock"]["running"] is True
    assert started["score"] == {"home": 0, "away": 0}

    first_goal = client.post(
        f"/api/matches/{match_id}/events",
        json={
            "type": "goal",
            "minute": 5,
            "player_id": players["Орлов"].id,
            "assist_player_id": players["Белов"].id,
        },
        headers=headers,
    )
    assert first_goal.status_code == 201
    assert first_goal.json()["assist"]["full_name"] == "Белов"

    paused = set_status("paused")
    assert paused["clock"]["running"] is False
    assert paused["score"] == {"home": 1, "away": 0}

    # Делаем вид, что первый тайм шёл 10 минут, а перерыв длился 20.
    asyncio.run(_move_journal_back(match_id, [30, 20]))
    resumed = set_status("live")
    assert resumed["clock"]["running"] is True
    # Перерыв не считается: сыграно 10 минут, идёт 11-я.
    assert 600 <= resumed["clock"]["elapsed_seconds"] < 660
    assert resumed["clock"]["minute"] == 11

    second_goal = client.post(
        f"/api/matches/{match_id}/events",
        json={"type": "goal", "player_id": players["Зайцев"].id},
        headers=headers,
    )
    assert second_goal.status_code == 201
    assert second_goal.json()["minute"] == 11

    finished = set_status("finished")
    assert finished["status"] == "finished"
    assert finished["clock"]["running"] is False
    assert finished["score"] == {"home": 1, "away": 1}
    assert finished["score"] == goals_by_team_from_feed(finished)
    assert [event["minute"] for event in finished["events"]] == [5, 11]


def test_own_goal_counts_for_opponent(
    client: TestClient, match_day: MatchDay, users: dict[UserRole, models.User]
):
    match_id = match_day.matches["live"].id
    beta = match_day.teams["Бета"]

    response = client.post(
        f"/api/matches/{match_id}/events",
        json={
            "type": "goal",
            "minute": 3,
            "player_id": match_day.players["Зайцев"].id,
            "is_own_goal": True,
        },
        headers=bearer(users[UserRole.OPERATOR]),
    )

    assert response.status_code == 201
    assert response.json()["team_id"] == beta.id
    match = client.get(f"/api/matches/{match_id}").json()
    assert match["score"] == {"home": 1, "away": 0}
    assert match["score"] == goals_by_team_from_feed(match)


def test_events_sorted_by_minute_then_creation(
    client: TestClient, match_day: MatchDay, users: dict[UserRole, models.User]
):
    headers = bearer(users[UserRole.OPERATOR])
    match_id = match_day.matches["live"].id
    players = match_day.players
    created = []
    for surname, minute in [("Орлов", 20), ("Зайцев", 7), ("Белов", 20)]:
        response = client.post(
            f"/api/matches/{match_id}/events",
            json={
                "type": "yellow_card",
                "minute": minute,
                "player_id": players[surname].id,
            },
            headers=headers,
        )
        created.append(response.json()["id"])

    events = client.get(f"/api/matches/{match_id}").json()["events"]

    assert [event["id"] for event in events] == [created[1], created[0], created[2]]


# ---------- Смена статуса ----------


def test_scheduled_match_can_be_cancelled(
    client: TestClient, match_day: MatchDay, users: dict[UserRole, models.User]
):
    response = client.patch(
        f"/api/matches/{match_day.matches['scheduled'].id}/status",
        json={"status": "cancelled"},
        headers=bearer(users[UserRole.OPERATOR]),
    )

    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"
    assert response.json()["score"] is None


@pytest.mark.parametrize(
    ("match_key", "new_status"),
    [
        ("scheduled", "finished"),
        ("scheduled", "paused"),
        ("live", "scheduled"),
        ("live", "live"),
        ("finished", "live"),
        ("finished", "cancelled"),
    ],
)
def test_invalid_transition_returns_409(
    client: TestClient,
    match_day: MatchDay,
    users: dict[UserRole, models.User],
    match_key: str,
    new_status: str,
):
    response = client.patch(
        f"/api/matches/{match_day.matches[match_key].id}/status",
        json={"status": new_status},
        headers=bearer(users[UserRole.OPERATOR]),
    )

    assert response.status_code == 409
    assert response.json() == {
        "detail": f"Нельзя перевести матч из {match_key} в {new_status}"
    }


# ---------- Новое событие ----------


def test_event_in_not_started_match_returns_409(
    client: TestClient, match_day: MatchDay, users: dict[UserRole, models.User]
):
    match_id = match_day.matches["scheduled"].id

    response = client.post(
        f"/api/matches/{match_id}/events",
        json={"type": "goal", "minute": 1, "player_id": match_day.players["Орлов"].id},
        headers=bearer(users[UserRole.OPERATOR]),
    )

    assert response.status_code == 409
    assert "идущий матч" in response.json()["detail"]
    assert asyncio.run(_event_count(match_id)) == 0


def test_minute_defaults_to_match_clock(
    client: TestClient, match_day: MatchDay, users: dict[UserRole, models.User]
):
    response = client.post(
        f"/api/matches/{match_day.matches['live'].id}/events",
        json={"type": "red_card", "player_id": match_day.players["Котов"].id},
        headers=bearer(users[UserRole.OPERATOR]),
    )

    assert response.status_code == 201
    assert response.json()["minute"] == 6
    assert response.json()["assist"] is None


@pytest.mark.parametrize(
    ("changes", "detail"),
    [
        ({"player": "Лебедев"}, "Игрок не играет в этом матче"),
        ({"player_id": MISSING_ID}, "Игрок не играет в этом матче"),
        (
            {"assist": "Зайцев"},
            "Ассистент должен быть из той же команды, что и забивший",
        ),
        ({"assist": "Орлов"}, "Игрок не может отдать передачу сам себе"),
        ({"assist": "Белов", "type": "yellow_card"}, "У карточки не бывает ассистента"),
        ({"assist": "Белов", "is_own_goal": True}, "У автогола не бывает ассистента"),
        ({"type": "red_card", "is_own_goal": True}, "Автоголом может быть только гол"),
        ({"minute": 151}, "Минута должна быть от 0 до 150"),
        ({"minute": -1}, "Минута должна быть от 0 до 150"),
    ],
)
def test_invalid_event_returns_422(
    client: TestClient,
    match_day: MatchDay,
    users: dict[UserRole, models.User],
    changes: dict,
    detail: str,
):
    players = match_day.players
    match_id = match_day.matches["live"].id
    changes = dict(changes)
    body = {"type": "goal", "minute": 10, "player_id": players["Орлов"].id}
    if "player" in changes:
        body["player_id"] = players[changes.pop("player")].id
    if "assist" in changes:
        body["assist_player_id"] = players[changes.pop("assist")].id
    body.update(changes)

    response = client.post(
        f"/api/matches/{match_id}/events",
        json=body,
        headers=bearer(users[UserRole.OPERATOR]),
    )

    assert response.status_code == 422
    assert response.json() == {"detail": detail}
    assert asyncio.run(_event_count(match_id)) == 0


def test_repeated_client_id_returns_existing_event(
    client: TestClient, match_day: MatchDay, users: dict[UserRole, models.User]
):
    headers = bearer(users[UserRole.OPERATOR])
    match_id = match_day.matches["live"].id
    client_id = str(uuid.uuid4())
    body = {
        "type": "goal",
        "minute": 4,
        "player_id": match_day.players["Орлов"].id,
        "client_id": client_id,
    }

    first = client.post(f"/api/matches/{match_id}/events", json=body, headers=headers)
    second = client.post(f"/api/matches/{match_id}/events", json=body, headers=headers)

    assert first.status_code == 201
    assert first.json()["client_id"] == client_id
    assert second.status_code == 200
    assert second.json() == first.json()
    assert asyncio.run(_event_count(match_id)) == 1
    assert client.get(f"/api/matches/{match_id}").json()["score"] == {
        "home": 1,
        "away": 0,
    }


def test_repeated_client_id_after_match_finished_returns_existing_event(
    client: TestClient, match_day: MatchDay, users: dict[UserRole, models.User]
):
    """Ответ на первую отправку потерялся, а матч за это время завершили."""
    headers = bearer(users[UserRole.OPERATOR])
    match_id = match_day.matches["live"].id
    body = {
        "type": "goal",
        "minute": 4,
        "player_id": match_day.players["Орлов"].id,
        "client_id": str(uuid.uuid4()),
    }
    first = client.post(f"/api/matches/{match_id}/events", json=body, headers=headers)
    client.patch(
        f"/api/matches/{match_id}/status", json={"status": "finished"}, headers=headers
    )

    repeated = client.post(
        f"/api/matches/{match_id}/events", json=body, headers=headers
    )

    assert repeated.status_code == 200
    assert repeated.json()["id"] == first.json()["id"]


def test_client_id_from_another_match_returns_409(
    client: TestClient, match_day: MatchDay, users: dict[UserRole, models.User]
):
    headers = bearer(users[UserRole.OPERATOR])
    client_id = str(uuid.uuid4())
    body = {
        "type": "goal",
        "minute": 4,
        "player_id": match_day.players["Орлов"].id,
        "client_id": client_id,
    }
    client.post(
        f"/api/matches/{match_day.matches['live'].id}/events",
        json=body,
        headers=headers,
    )
    client.patch(
        f"/api/matches/{match_day.matches['scheduled'].id}/status",
        json={"status": "live"},
        headers=headers,
    )

    response = client.post(
        f"/api/matches/{match_day.matches['scheduled'].id}/events",
        json=body,
        headers=headers,
    )

    assert response.status_code == 409


# ---------- Исправление и удаление ----------


def test_patch_event_in_finished_match(
    client: TestClient, match_day: MatchDay, users: dict[UserRole, models.User]
):
    players = match_day.players

    response = client.patch(
        f"/api/events/{match_day.goal_id}",
        json={
            "minute": 12,
            "player_id": players["Белов"].id,
            "assist_player_id": players["Орлов"].id,
        },
        headers=bearer(users[UserRole.OPERATOR]),
    )

    assert response.status_code == 200
    assert response.json() == {
        "id": match_day.goal_id,
        "minute": 12,
        "type": "goal",
        "team_id": match_day.teams["Альфа"].id,
        "player": player_short(players["Белов"]),
        "assist": player_short(players["Орлов"]),
        "is_own_goal": False,
        "client_id": None,
    }


def test_patch_goal_into_own_goal_changes_score(
    client: TestClient, match_day: MatchDay, users: dict[UserRole, models.User]
):
    match_id = match_day.matches["finished"].id

    response = client.patch(
        f"/api/events/{match_day.goal_id}",
        json={"is_own_goal": True, "assist_player_id": None},
        headers=bearer(users[UserRole.OPERATOR]),
    )

    assert response.status_code == 200
    assert response.json()["is_own_goal"] is True
    assert response.json()["assist"] is None
    assert client.get(f"/api/matches/{match_id}").json()["score"] == {
        "home": 0,
        "away": 1,
    }


@pytest.mark.parametrize(
    ("body", "detail"),
    [
        ({"type": "yellow_card"}, "У карточки не бывает ассистента"),
        ({"minute": None}, "Поле minute не может быть пустым"),
        ({"minute": 200}, "Минута должна быть от 0 до 150"),
    ],
)
def test_invalid_patch_returns_422_and_keeps_event(
    client: TestClient,
    match_day: MatchDay,
    users: dict[UserRole, models.User],
    body: dict,
    detail: str,
):
    response = client.patch(
        f"/api/events/{match_day.goal_id}",
        json=body,
        headers=bearer(users[UserRole.OPERATOR]),
    )

    assert response.status_code == 422
    assert response.json() == {"detail": detail}
    match = client.get(f"/api/matches/{match_day.matches['finished'].id}").json()
    assert match["events"][0]["minute"] == 10
    assert match["events"][0]["type"] == "goal"


def test_delete_event_recalculates_score(
    client: TestClient, match_day: MatchDay, users: dict[UserRole, models.User]
):
    headers = bearer(users[UserRole.OPERATOR])
    match_id = match_day.matches["finished"].id

    response = client.delete(f"/api/events/{match_day.goal_id}", headers=headers)

    assert response.status_code == 204
    match = client.get(f"/api/matches/{match_id}").json()
    assert match["events"] == []
    assert match["score"] == {"home": 0, "away": 0}
    again = client.delete(f"/api/events/{match_day.goal_id}", headers=headers)
    assert again.status_code == 404


# ---------- Права ----------


def _write_requests(day: MatchDay) -> list[tuple[str, str, dict | None]]:
    live_id = day.matches["live"].id
    goal = {"type": "goal", "minute": 1, "player_id": day.players["Орлов"].id}
    return [
        ("POST", f"/api/matches/{live_id}/events", goal),
        ("PATCH", f"/api/events/{day.goal_id}", {"minute": 11}),
        ("DELETE", f"/api/events/{day.goal_id}", None),
        ("PATCH", f"/api/matches/{live_id}/status", {"status": "paused"}),
    ]


def test_write_without_token_returns_401(client: TestClient, match_day: MatchDay):
    for method, url, body in _write_requests(match_day):
        response = client.request(method, url, json=body)

        assert response.status_code == 401, (method, url)


def test_viewer_cannot_write(
    client: TestClient, match_day: MatchDay, users: dict[UserRole, models.User]
):
    headers = bearer(users[UserRole.VIEWER])
    for method, url, body in _write_requests(match_day):
        response = client.request(method, url, json=body, headers=headers)

        assert response.status_code == 403, (method, url)
    assert asyncio.run(_event_count(match_day.matches["finished"].id)) == 1


@pytest.mark.parametrize("role", [UserRole.OPERATOR, UserRole.ADMIN])
def test_operator_and_admin_can_write(
    client: TestClient,
    match_day: MatchDay,
    users: dict[UserRole, models.User],
    role: UserRole,
):
    headers = bearer(users[role])
    expected = [201, 200, 204, 200]
    for (method, url, body), status_code in zip(
        _write_requests(match_day), expected, strict=True
    ):
        response = client.request(method, url, json=body, headers=headers)

        assert response.status_code == status_code, (method, url, response.json())


def test_anyone_can_read(client: TestClient, match_day: MatchDay):
    match_id = match_day.matches["finished"].id

    assert client.get("/api/matches").status_code == 200
    assert client.get(f"/api/matches/{match_id}").status_code == 200
