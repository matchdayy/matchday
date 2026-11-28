"""Ручки администратора: турниры, туры и матчи календаря.

База настоящая. Турниры, созданные через ручки, фикстура created
удаляет после теста; готовый турнир с событиями даёт sample_tournament.
"""

import asyncio
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy import update

from app import models
from app.auth import create_access_token
from app.config import settings
from app.models import UserRole
from app.services.tournament_status import today_utc
from tests.conftest import SampleTournament, _delete_tournament, session_maker

TEST_SECRET = "test-secret-only-for-pytest-0123456789"
MISSING_ID = 999_999_999
DEADLINE = "2026-12-01T18:00:00+03:00"


@pytest.fixture(autouse=True)
def secret_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """Свой ключ, чтобы тесты не зависели от APP_SECRET_KEY на машине."""
    monkeypatch.setattr(settings, "secret_key", TEST_SECRET)


def bearer(user: models.User) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(user_id=user.id)}"}


@pytest.fixture
def created() -> Iterator[list[int]]:
    """Сюда тест складывает id созданных турниров, после теста они удаляются."""
    tournament_ids: list[int] = []
    yield tournament_ids
    for tournament_id in tournament_ids:
        asyncio.run(_delete_tournament(tournament_id))


class Admin:
    """Клиент от имени администратора: короче писать запросы в тестах."""

    def __init__(self, client: TestClient, user: models.User, created: list[int]):
        self.client = client
        self.headers = bearer(user)
        self.created = created

    def send(self, method: str, path: str, json: object = None) -> Response:
        return self.client.request(method, path, json=json, headers=self.headers)

    def tournament(self, **fields: object) -> dict:
        today = today_utc()
        body = {
            "name": "Кубок первокурсников",
            "sport": "football",
            "start_date": (today - timedelta(days=5)).isoformat(),
            "end_date": (today + timedelta(days=20)).isoformat(),
            **fields,
        }
        response = self.send("POST", "/api/tournaments", body)
        assert response.status_code == 201, response.text
        self.created.append(response.json()["id"])
        return response.json()

    def round(self, tournament_id: int, number: int) -> dict:
        response = self.send(
            "POST",
            f"/api/tournaments/{tournament_id}/rounds",
            {"number": number, "title": f"Тур {number}", "deadline": DEADLINE},
        )
        assert response.status_code == 201, response.text
        return response.json()


@pytest.fixture
def admin(
    client: TestClient, users: dict[UserRole, models.User], created: list[int]
) -> Admin:
    return Admin(client, users[UserRole.ADMIN], created)


async def _add_teams(tournament_id: int, names: list[str]) -> list[int]:
    async with session_maker() as db:
        teams = [models.Team(tournament_id=tournament_id, name=name) for name in names]
        db.add_all(teams)
        await db.commit()
        return [team.id for team in teams]


def add_teams(tournament_id: int, *names: str) -> list[int]:
    return asyncio.run(_add_teams(tournament_id, list(names)))


async def _close_round(round_id: int) -> None:
    async with session_maker() as db:
        await db.execute(
            update(models.Round)
            .where(models.Round.id == round_id)
            .values(closed_at=datetime.now(tz=UTC))
        )
        await db.commit()


# ---------- Доступ ----------

ADMIN_REQUESTS = [
    ("POST", "/api/tournaments"),
    ("PATCH", "/api/tournaments/1"),
    ("DELETE", "/api/tournaments/1"),
    ("POST", "/api/tournaments/1/rounds"),
    ("PATCH", "/api/rounds/1"),
    ("DELETE", "/api/rounds/1"),
    ("POST", "/api/tournaments/1/matches"),
    ("PATCH", "/api/matches/1"),
    ("DELETE", "/api/matches/1"),
]


@pytest.mark.parametrize(("method", "path"), ADMIN_REQUESTS)
def test_admin_endpoints_need_login(client: TestClient, method: str, path: str):
    response = client.request(method, path, json={})

    assert response.status_code == 401


@pytest.mark.parametrize(("method", "path"), ADMIN_REQUESTS)
@pytest.mark.parametrize("role", [UserRole.VIEWER, UserRole.OPERATOR])
def test_admin_endpoints_forbidden_for_others(
    client: TestClient,
    users: dict[UserRole, models.User],
    role: UserRole,
    method: str,
    path: str,
):
    response = client.request(method, path, json={}, headers=bearer(users[role]))

    assert response.status_code == 403


# ---------- Турниры ----------


def test_create_tournament(client: TestClient, admin: Admin):
    created = admin.tournament(name="  Кубок ИТМО  ")

    loaded = client.get(f"/api/tournaments/{created['id']}")

    assert created["name"] == "Кубок ИТМО"
    assert created["sport"] == "football"
    assert created["start_date"] == (today_utc() - timedelta(days=5)).isoformat()
    assert created["status"] == "ongoing"
    assert loaded.json() == created


def test_tournament_end_before_start_is_422(admin: Admin):
    response = admin.send(
        "POST",
        "/api/tournaments",
        {
            "name": "Наоборот",
            "sport": "football",
            "start_date": "2026-12-20",
            "end_date": "2026-11-20",
        },
    )

    assert response.status_code == 422
    assert "раньше, чем начался" in response.json()["detail"][0]["msg"]


def test_update_tournament(admin: Admin):
    tournament = admin.tournament()

    renamed = admin.send(
        "PATCH", f"/api/tournaments/{tournament['id']}", {"name": "Новое имя"}
    )
    bad_dates = admin.send(
        "PATCH",
        f"/api/tournaments/{tournament['id']}",
        {"end_date": (today_utc() - timedelta(days=30)).isoformat()},
    )
    null_name = admin.send(
        "PATCH", f"/api/tournaments/{tournament['id']}", {"name": None}
    )
    missing = admin.send("PATCH", f"/api/tournaments/{MISSING_ID}", {"name": "Х"})

    assert renamed.status_code == 200
    assert renamed.json() == {**tournament, "name": "Новое имя"}
    assert bad_dates.status_code == 422
    assert null_name.status_code == 422
    assert missing.status_code == 404


def test_delete_empty_tournament(client: TestClient, admin: Admin):
    tournament = admin.tournament()
    add_teams(tournament["id"], "Альфа", "Бета")

    response = admin.send("DELETE", f"/api/tournaments/{tournament['id']}")

    assert response.status_code == 204
    assert client.get(f"/api/tournaments/{tournament['id']}").status_code == 404


def test_delete_tournament_with_events_is_409(
    client: TestClient, admin: Admin, sample_tournament: SampleTournament
):
    tournament_id = sample_tournament.tournament.id

    response = admin.send("DELETE", f"/api/tournaments/{tournament_id}")

    assert response.status_code == 409
    assert client.get(f"/api/tournaments/{tournament_id}").status_code == 200


# ---------- Туры ----------


def test_rounds_crud(client: TestClient, admin: Admin):
    tournament_id = admin.tournament()["id"]
    second = admin.round(tournament_id, 2)
    first = admin.round(tournament_id, 1)

    listed = client.get(f"/api/tournaments/{tournament_id}/rounds")
    duplicate = admin.send(
        "POST",
        f"/api/tournaments/{tournament_id}/rounds",
        {"number": 1, "title": "Ещё один", "deadline": DEADLINE},
    )
    renamed = admin.send(
        "PATCH", f"/api/rounds/{second['id']}", {"title": "Финал", "number": 3}
    )
    taken_number = admin.send("PATCH", f"/api/rounds/{second['id']}", {"number": 1})
    deleted = admin.send("DELETE", f"/api/rounds/{first['id']}")

    assert first["tournament_id"] == tournament_id
    assert first["closed_at"] is None
    assert datetime.fromisoformat(first["deadline"]) == datetime.fromisoformat(DEADLINE)
    assert [r["number"] for r in listed.json()] == [1, 2]
    assert duplicate.status_code == 409
    assert renamed.json() == {**second, "title": "Финал", "number": 3}
    assert taken_number.status_code == 409
    assert deleted.status_code == 204
    remaining = client.get(f"/api/tournaments/{tournament_id}/rounds").json()
    assert [r["id"] for r in remaining] == [second["id"]]


def test_round_deadline_needs_timezone(admin: Admin):
    tournament_id = admin.tournament()["id"]

    response = admin.send(
        "POST",
        f"/api/tournaments/{tournament_id}/rounds",
        {"number": 1, "title": "Тур 1", "deadline": "2026-12-01T18:00:00"},
    )

    assert response.status_code == 422


def test_closed_round_cannot_change(admin: Admin):
    tournament_id = admin.tournament()["id"]
    round_id = admin.round(tournament_id, 1)["id"]
    asyncio.run(_close_round(round_id))

    patched = admin.send("PATCH", f"/api/rounds/{round_id}", {"title": "Другой"})
    deleted = admin.send("DELETE", f"/api/rounds/{round_id}")

    assert patched.status_code == 409
    assert deleted.status_code == 409


def test_rounds_of_missing_tournament_is_404(client: TestClient):
    response = client.get(f"/api/tournaments/{MISSING_ID}/rounds")

    assert response.status_code == 404


# ---------- Матчи календаря ----------


def match_body(home: int, away: int, **fields: object) -> dict:
    return {
        "home_team_id": home,
        "away_team_id": away,
        "starts_at": "2026-12-01T15:00:00+03:00",
        "venue": "Стадион ИТМО",
        "round_id": None,
        **fields,
    }


def test_create_match(admin: Admin):
    tournament_id = admin.tournament()["id"]
    home, away = add_teams(tournament_id, "Альфа", "Бета")
    round_id = admin.round(tournament_id, 1)["id"]

    response = admin.send(
        "POST",
        f"/api/tournaments/{tournament_id}/matches",
        match_body(home, away, round_id=round_id),
    )

    assert response.status_code == 201, response.text
    match = response.json()
    # Ответ в той же форме, что GET /api/matches/{id}.
    assert match["tournament"]["id"] == tournament_id
    assert match["round"] == {"id": round_id, "number": 1, "title": "Тур 1"}
    assert match["events"] == []
    assert match["status"] == "scheduled"
    assert match["score"] is None
    assert match["venue"] == "Стадион ИТМО"
    assert (match["home_team"]["name"], match["away_team"]["name"]) == (
        "Альфа",
        "Бета",
    )


def test_match_team_checks(admin: Admin):
    tournament_id = admin.tournament()["id"]
    other_id = admin.tournament(name="Другой")["id"]
    home, away = add_teams(tournament_id, "Альфа", "Бета")
    (stranger,) = add_teams(other_id, "Чужие")
    other_round = admin.round(other_id, 1)["id"]
    path = f"/api/tournaments/{tournament_id}/matches"

    same_team = admin.send("POST", path, match_body(home, home))
    foreign_team = admin.send("POST", path, match_body(home, stranger))
    foreign_round = admin.send(
        "POST", path, match_body(home, away, round_id=other_round)
    )
    missing_tournament = admin.send(
        "POST", f"/api/tournaments/{MISSING_ID}/matches", match_body(home, away)
    )

    assert same_team.status_code == 422
    assert foreign_team.status_code == 422
    assert foreign_team.json() == {
        "detail": f"Команда с id {stranger} не играет в этом турнире"
    }
    assert foreign_round.status_code == 422
    assert missing_tournament.status_code == 404


def test_update_match(admin: Admin):
    tournament_id = admin.tournament()["id"]
    alpha, beta, gamma = add_teams(tournament_id, "Альфа", "Бета", "Гамма")
    round_id = admin.round(tournament_id, 1)["id"]
    match = admin.send(
        "POST", f"/api/tournaments/{tournament_id}/matches", match_body(alpha, beta)
    ).json()

    moved = admin.send(
        "PATCH",
        f"/api/matches/{match['id']}",
        {"away_team_id": gamma, "venue": None, "round_id": round_id},
    )
    same_teams = admin.send(
        "PATCH", f"/api/matches/{match['id']}", {"home_team_id": gamma}
    )
    missing = admin.send("PATCH", f"/api/matches/{MISSING_ID}", {"venue": "Х"})

    assert moved.status_code == 200, moved.text
    assert moved.json()["away_team"]["name"] == "Гамма"
    assert moved.json()["venue"] is None
    assert same_teams.status_code == 422
    assert missing.status_code == 404


def test_match_with_events_keeps_teams(
    admin: Admin, sample_tournament: SampleTournament
):
    finished = sample_tournament.matches[0]
    gamma = sample_tournament.teams["Гамма"].id

    teams_changed = admin.send(
        "PATCH", f"/api/matches/{finished.id}", {"away_team_id": gamma}
    )
    venue_changed = admin.send(
        "PATCH", f"/api/matches/{finished.id}", {"venue": "Манеж"}
    )

    assert teams_changed.status_code == 409
    assert venue_changed.status_code == 200
    assert venue_changed.json()["score"] == {"home": 2, "away": 1}


def test_delete_match(client: TestClient, admin: Admin):
    tournament_id = admin.tournament()["id"]
    home, away = add_teams(tournament_id, "Альфа", "Бета")
    match = admin.send(
        "POST", f"/api/tournaments/{tournament_id}/matches", match_body(home, away)
    ).json()

    response = admin.send("DELETE", f"/api/matches/{match['id']}")

    assert response.status_code == 204
    assert client.get(f"/api/tournaments/{tournament_id}/matches").json() == []


def test_tournament_matches_include_round(client: TestClient, admin: Admin):
    tournament_id = admin.tournament()["id"]
    home, away = add_teams(tournament_id, "Альфа", "Бета")
    round_id = admin.round(tournament_id, 1)["id"]
    path = f"/api/tournaments/{tournament_id}/matches"
    admin.send("POST", path, match_body(home, away, round_id=round_id))
    admin.send("POST", path, match_body(away, home))

    matches = client.get(path).json()

    assert [match["round"] for match in matches] == [
        {"id": round_id, "number": 1, "title": "Тур 1"},
        None,
    ]


def test_delete_match_with_events_is_409(
    admin: Admin, sample_tournament: SampleTournament
):
    finished = sample_tournament.matches[0]

    response = admin.send("DELETE", f"/api/matches/{finished.id}")

    assert response.status_code == 409
    detail = response.json()["detail"]
    assert detail.startswith("В матче уже есть события, удалить его нельзя.")
    assert "удалите его события" in detail
    assert "отмените" not in detail


def test_match_can_be_deleted_after_its_events(
    client: TestClient, admin: Admin, sample_tournament: SampleTournament
):
    """Совет из текста отказа выполним: без событий матч удаляется."""
    live = sample_tournament.matches[1]
    match = client.get(f"/api/matches/{live.id}").json()
    for event in match["events"]:
        admin.send("DELETE", f"/api/events/{event['id']}")

    response = admin.send("DELETE", f"/api/matches/{live.id}")

    assert response.status_code == 204


def test_match_into_closed_round_is_409(admin: Admin):
    tournament_id = admin.tournament()["id"]
    home, away = add_teams(tournament_id, "Альфа", "Бета")
    round_id = admin.round(tournament_id, 1)["id"]
    asyncio.run(_close_round(round_id))

    response = admin.send(
        "POST",
        f"/api/tournaments/{tournament_id}/matches",
        match_body(home, away, round_id=round_id),
    )

    assert response.status_code == 409


# ---------- Сценарий из задачи ----------


def test_tournament_with_two_rounds_and_four_matches(client: TestClient, admin: Admin):
    tournament_id = admin.tournament()["id"]
    alpha, beta, gamma, delta = add_teams(
        tournament_id, "Альфа", "Бета", "Гамма", "Дельта"
    )
    rounds = [admin.round(tournament_id, number)["id"] for number in (1, 2)]
    schedule = [
        (alpha, beta, rounds[0], "2026-12-01T12:00:00+03:00"),
        (gamma, delta, rounds[0], "2026-12-01T14:00:00+03:00"),
        (alpha, gamma, rounds[1], "2026-12-08T12:00:00+03:00"),
        (beta, delta, rounds[1], "2026-12-08T14:00:00+03:00"),
    ]

    responses = [
        admin.send(
            "POST",
            f"/api/tournaments/{tournament_id}/matches",
            match_body(home, away, round_id=round_id, starts_at=starts_at),
        )
        for home, away, round_id, starts_at in schedule
    ]
    matches = client.get(f"/api/tournaments/{tournament_id}/matches").json()
    listed_rounds = client.get(f"/api/tournaments/{tournament_id}/rounds").json()

    assert [response.status_code for response in responses] == [201] * 4
    assert [(m["home_team"]["id"], m["away_team"]["id"]) for m in matches] == [
        (home, away) for home, away, _, _ in schedule
    ]
    assert [r["id"] for r in listed_rounds] == rounds
