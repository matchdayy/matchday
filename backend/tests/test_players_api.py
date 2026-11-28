import asyncio
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from app import models
from app.auth import create_access_token
from app.config import settings
from app.models import FantasyPointsReason, UserRole
from tests.conftest import SampleTournament, session_maker

TEST_SECRET = "test-secret-only-for-pytest-0123456789"
MISSING_ID = 999_999_999


@pytest.fixture(autouse=True)
def secret_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """Свой ключ, чтобы тесты не зависели от APP_SECRET_KEY на машине."""
    monkeypatch.setattr(settings, "secret_key", TEST_SECRET)


def bearer(user: models.User) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(user_id=user.id)}"}


async def _fantasy_price(player_id: int) -> int:
    async with session_maker() as db:
        player = await db.get(models.Player, player_id)
        return player.fantasy_price


def fantasy_price(player_id: int) -> int:
    return asyncio.run(_fantasy_price(player_id))


def test_get_player_with_team_and_stats(
    client: TestClient, sample_tournament: SampleTournament
):
    belov = sample_tournament.players["Артём Белов"]
    alpha = sample_tournament.teams["Альфа"]

    response = client.get(f"/api/players/{belov.id}")

    assert response.status_code == 200
    assert response.json() == {
        "id": belov.id,
        "full_name": "Артём Белов",
        "number": 8,
        "position": None,
        "photo_url": None,
        "team": {"id": alpha.id, "name": "Альфа", "logo_url": None},
        "stats": {"goals": 0, "assists": 1, "yellow_cards": 1, "red_cards": 0},
    }


def test_player_stats_skip_own_goals(
    client: TestClient, sample_tournament: SampleTournament
):
    # У Зайцева два гола и один автогол: автогол в его статистику не идёт.
    zaitsev = sample_tournament.players["Павел Зайцев"]

    response = client.get(f"/api/players/{zaitsev.id}")

    assert response.json()["stats"] == {
        "goals": 2,
        "assists": 0,
        "yellow_cards": 0,
        "red_cards": 0,
    }


def test_get_missing_player_is_404(client: TestClient):
    response = client.get(f"/api/players/{MISSING_ID}")

    assert response.status_code == 404
    assert response.json() == {"detail": "Игрок не найден"}


def test_admin_adds_player(
    client: TestClient,
    sample_tournament: SampleTournament,
    users: dict[UserRole, models.User],
):
    gamma = sample_tournament.teams["Гамма"]

    response = client.post(
        "/api/players",
        json={
            "team_id": gamma.id,
            "full_name": "Иван Петров",
            "position": "GK",
            "number": 1,
        },
        headers=bearer(users[UserRole.ADMIN]),
    )

    assert response.status_code == 201
    created = response.json()
    assert created == {
        "id": created["id"],
        "full_name": "Иван Петров",
        "number": 1,
        "position": "GK",
        "photo_url": None,
        "team": {"id": gamma.id, "name": "Гамма", "logo_url": None},
        "stats": {"goals": 0, "assists": 0, "yellow_cards": 0, "red_cards": 0},
    }
    assert fantasy_price(created["id"]) == 5
    team = client.get(f"/api/teams/{gamma.id}").json()
    assert [player["id"] for player in team["players"]] == [created["id"]]


def test_add_player_with_price(
    client: TestClient,
    sample_tournament: SampleTournament,
    users: dict[UserRole, models.User],
):
    response = client.post(
        "/api/players",
        json={
            "team_id": sample_tournament.teams["Гамма"].id,
            "full_name": "Иван Петров",
            "price": 12,
        },
        headers=bearer(users[UserRole.ADMIN]),
    )

    assert response.status_code == 201
    assert fantasy_price(response.json()["id"]) == 12


def test_players_without_number_do_not_clash(
    client: TestClient,
    sample_tournament: SampleTournament,
    users: dict[UserRole, models.User],
):
    team_id = sample_tournament.teams["Гамма"].id
    admin = bearer(users[UserRole.ADMIN])

    first = client.post(
        "/api/players", json={"team_id": team_id, "full_name": "Первый"}, headers=admin
    )
    second = client.post(
        "/api/players", json={"team_id": team_id, "full_name": "Второй"}, headers=admin
    )

    assert first.status_code == 201
    assert second.status_code == 201


def test_add_player_with_taken_number_is_409(
    client: TestClient,
    sample_tournament: SampleTournament,
    users: dict[UserRole, models.User],
):
    response = client.post(
        "/api/players",
        json={
            "team_id": sample_tournament.teams["Альфа"].id,
            "full_name": "Иван Петров",
            "number": 9,
        },
        headers=bearer(users[UserRole.ADMIN]),
    )

    assert response.status_code == 409
    assert response.json() == {"detail": "Этот номер в команде уже занят"}


def test_add_player_to_missing_team_is_404(
    client: TestClient, users: dict[UserRole, models.User]
):
    response = client.post(
        "/api/players",
        json={"team_id": MISSING_ID, "full_name": "Иван Петров"},
        headers=bearer(users[UserRole.ADMIN]),
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "Команда не найдена"}


@pytest.mark.parametrize("number", [-1, 100])
def test_add_player_with_number_out_of_range_is_422(
    client: TestClient,
    sample_tournament: SampleTournament,
    users: dict[UserRole, models.User],
    number: int,
):
    response = client.post(
        "/api/players",
        json={
            "team_id": sample_tournament.teams["Гамма"].id,
            "full_name": "Иван Петров",
            "number": number,
        },
        headers=bearer(users[UserRole.ADMIN]),
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("POST", "/api/players", {"team_id": 1, "full_name": "Иван Петров"}),
        ("PATCH", "/api/players/1", {"price": 10}),
        ("DELETE", "/api/players/1", None),
    ],
)
def test_player_changes_need_login(
    client: TestClient, method: str, path: str, body: dict | None
):
    response = client.request(method, path, json=body)

    assert response.status_code == 401


@pytest.mark.parametrize("role", [UserRole.VIEWER, UserRole.OPERATOR])
@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("POST", "/api/players", {"team_id": 1, "full_name": "Иван Петров"}),
        ("PATCH", "/api/players/1", {"price": 10}),
        ("DELETE", "/api/players/1", None),
    ],
)
def test_player_changes_forbidden_for_non_admin(
    client: TestClient,
    users: dict[UserRole, models.User],
    role: UserRole,
    method: str,
    path: str,
    body: dict | None,
):
    response = client.request(method, path, json=body, headers=bearer(users[role]))

    assert response.status_code == 403


def test_admin_changes_player_price(
    client: TestClient,
    sample_tournament: SampleTournament,
    users: dict[UserRole, models.User],
):
    orlov = sample_tournament.players["Никита Орлов"]
    before = client.get(f"/api/players/{orlov.id}").json()

    response = client.patch(
        f"/api/players/{orlov.id}",
        json={"price": 15},
        headers=bearer(users[UserRole.ADMIN]),
    )

    assert response.status_code == 200
    assert response.json() == before
    assert fantasy_price(orlov.id) == 15


def test_admin_edits_player_fields(
    client: TestClient,
    sample_tournament: SampleTournament,
    users: dict[UserRole, models.User],
):
    orlov = sample_tournament.players["Никита Орлов"]

    response = client.patch(
        f"/api/players/{orlov.id}",
        json={
            "full_name": "Никита Орлов-Младший",
            "number": None,
            "position": "FW",
            "photo_url": "/orlov.jpg",
        },
        headers=bearer(users[UserRole.ADMIN]),
    )

    assert response.status_code == 200
    edited = response.json()
    assert edited["full_name"] == "Никита Орлов-Младший"
    assert edited["number"] is None
    assert edited["position"] == "FW"
    assert edited["photo_url"] == "/orlov.jpg"
    assert edited["stats"]["goals"] == 1
    assert client.get(f"/api/players/{orlov.id}").json() == edited


@pytest.mark.parametrize("price", [0, 21])
def test_price_out_of_range_is_422(
    client: TestClient,
    sample_tournament: SampleTournament,
    users: dict[UserRole, models.User],
    price: int,
):
    orlov = sample_tournament.players["Никита Орлов"]

    response = client.patch(
        f"/api/players/{orlov.id}",
        json={"price": price},
        headers=bearer(users[UserRole.ADMIN]),
    )

    assert response.status_code == 422
    assert fantasy_price(orlov.id) == 5


@pytest.mark.parametrize(
    "body", [{"number": 100}, {"full_name": None}, {"price": None}]
)
def test_invalid_player_patch_is_422(
    client: TestClient,
    sample_tournament: SampleTournament,
    users: dict[UserRole, models.User],
    body: dict,
):
    orlov = sample_tournament.players["Никита Орлов"]

    response = client.patch(
        f"/api/players/{orlov.id}", json=body, headers=bearer(users[UserRole.ADMIN])
    )

    assert response.status_code == 422


def test_patch_player_to_taken_number_is_409(
    client: TestClient,
    sample_tournament: SampleTournament,
    users: dict[UserRole, models.User],
):
    orlov = sample_tournament.players["Никита Орлов"]

    response = client.patch(
        f"/api/players/{orlov.id}",
        json={"number": 8},
        headers=bearer(users[UserRole.ADMIN]),
    )

    assert response.status_code == 409
    assert response.json() == {"detail": "Этот номер в команде уже занят"}


def test_patch_player_keeps_own_number(
    client: TestClient,
    sample_tournament: SampleTournament,
    users: dict[UserRole, models.User],
):
    orlov = sample_tournament.players["Никита Орлов"]

    response = client.patch(
        f"/api/players/{orlov.id}",
        json={"number": 9, "position": "FW"},
        headers=bearer(users[UserRole.ADMIN]),
    )

    assert response.status_code == 200


def test_patch_missing_player_is_404(
    client: TestClient, users: dict[UserRole, models.User]
):
    response = client.patch(
        f"/api/players/{MISSING_ID}",
        json={"price": 10},
        headers=bearer(users[UserRole.ADMIN]),
    )

    assert response.status_code == 404


def test_delete_player_with_events_is_409(
    client: TestClient,
    sample_tournament: SampleTournament,
    users: dict[UserRole, models.User],
):
    # У Белова нет своих голов, только передача и карточка — это тоже события.
    belov = sample_tournament.players["Артём Белов"]

    response = client.delete(
        f"/api/players/{belov.id}", headers=bearer(users[UserRole.ADMIN])
    )

    assert response.status_code == 409
    assert response.json() == {
        "detail": "У игрока есть события в матчах или фэнтези-очки, удалить его нельзя"
    }
    assert client.get(f"/api/players/{belov.id}").status_code == 200


def test_admin_deletes_player_without_events(
    client: TestClient,
    sample_tournament: SampleTournament,
    users: dict[UserRole, models.User],
):
    admin = bearer(users[UserRole.ADMIN])
    player = client.post(
        "/api/players",
        json={"team_id": sample_tournament.teams["Гамма"].id, "full_name": "Запасной"},
        headers=admin,
    ).json()

    response = client.delete(f"/api/players/{player['id']}", headers=admin)

    assert response.status_code == 204
    assert client.get(f"/api/players/{player['id']}").status_code == 404


async def _give_played_points(
    *, sample: SampleTournament, player_id: int, owner: models.User
) -> None:
    async with session_maker() as db:
        fantasy_team = models.FantasyTeam(
            user_id=owner.id, tournament_id=sample.tournament.id, name="Сборная"
        )
        round_ = models.Round(
            tournament_id=sample.tournament.id,
            number=1,
            title="Тур 1",
            deadline=datetime.now(tz=UTC),
        )
        db.add_all([fantasy_team, round_])
        await db.flush()
        db.add(
            models.FantasyPointsEntry(
                round_id=round_.id,
                fantasy_team_id=fantasy_team.id,
                player_id=player_id,
                match_id=sample.matches[2].id,
                reason=FantasyPointsReason.PLAYED,
                points=1,
            )
        )
        await db.commit()


def test_delete_player_with_fantasy_points_is_409(
    client: TestClient,
    sample_tournament: SampleTournament,
    users: dict[UserRole, models.User],
):
    """Очки за выход на поле есть и без событий; удаление стёрло бы итоги тура."""
    admin = users[UserRole.ADMIN]
    player = client.post(
        "/api/players",
        json={"team_id": sample_tournament.teams["Гамма"].id, "full_name": "Запасной"},
        headers=bearer(admin),
    ).json()
    asyncio.run(
        _give_played_points(
            sample=sample_tournament,
            player_id=player["id"],
            owner=users[UserRole.VIEWER],
        )
    )

    response = client.delete(f"/api/players/{player['id']}", headers=bearer(admin))

    assert response.status_code == 409


def test_delete_missing_player_is_404(
    client: TestClient, users: dict[UserRole, models.User]
):
    response = client.delete(
        f"/api/players/{MISSING_ID}", headers=bearer(users[UserRole.ADMIN])
    )

    assert response.status_code == 404
