import asyncio

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import models
from app.auth import create_access_token
from app.config import settings
from app.models import UserRole
from app.routers.db_errors import commit_or_409
from tests.conftest import SampleTournament, session_maker

TEST_SECRET = "test-secret-only-for-pytest-0123456789"
MISSING_ID = 999_999_999


@pytest.fixture(autouse=True)
def secret_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """Свой ключ, чтобы тесты не зависели от APP_SECRET_KEY на машине."""
    monkeypatch.setattr(settings, "secret_key", TEST_SECRET)


def bearer(user: models.User) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(user_id=user.id)}"}


def test_list_teams_sorted_by_name_with_players_count(
    client: TestClient, sample_tournament: SampleTournament
):
    teams = sample_tournament.teams

    response = client.get(
        "/api/teams", params={"tournament_id": sample_tournament.tournament.id}
    )

    assert response.status_code == 200
    assert response.json() == [
        {
            "id": teams["Альфа"].id,
            "name": "Альфа",
            "logo_url": None,
            "players_count": 2,
        },
        {"id": teams["Бета"].id, "name": "Бета", "logo_url": None, "players_count": 1},
        {
            "id": teams["Гамма"].id,
            "name": "Гамма",
            "logo_url": None,
            "players_count": 0,
        },
    ]


def test_list_teams_of_missing_tournament_is_404(client: TestClient):
    response = client.get("/api/teams", params={"tournament_id": MISSING_ID})

    assert response.status_code == 404
    assert response.json() == {"detail": "Турнир не найден"}


def test_get_team_with_players_by_number(
    client: TestClient, sample_tournament: SampleTournament
):
    team = sample_tournament.teams["Альфа"]
    orlov = sample_tournament.players["Никита Орлов"]
    belov = sample_tournament.players["Артём Белов"]

    response = client.get(f"/api/teams/{team.id}")

    assert response.status_code == 200
    assert response.json() == {
        "id": team.id,
        "name": "Альфа",
        "logo_url": None,
        "tournament": {"id": sample_tournament.tournament.id, "name": "Тестовый кубок"},
        "players": [
            {
                "id": belov.id,
                "full_name": "Артём Белов",
                "number": 8,
                "position": None,
                "photo_url": None,
            },
            {
                "id": orlov.id,
                "full_name": "Никита Орлов",
                "number": 9,
                "position": None,
                "photo_url": None,
            },
        ],
    }


def test_get_missing_team_is_404(client: TestClient):
    response = client.get(f"/api/teams/{MISSING_ID}")

    assert response.status_code == 404
    assert response.json() == {"detail": "Команда не найдена"}


def test_admin_creates_team(
    client: TestClient,
    sample_tournament: SampleTournament,
    users: dict[UserRole, models.User],
):
    tournament_id = sample_tournament.tournament.id

    response = client.post(
        "/api/teams",
        json={
            "tournament_id": tournament_id,
            "name": "  Дельта ",
            "logo_url": "/d.png",
        },
        headers=bearer(users[UserRole.ADMIN]),
    )

    assert response.status_code == 201
    created = response.json()
    assert created == {
        "id": created["id"],
        "name": "Дельта",
        "logo_url": "/d.png",
        "tournament": {"id": tournament_id, "name": "Тестовый кубок"},
        "players": [],
    }
    assert client.get(f"/api/teams/{created['id']}").json() == created


def test_create_team_with_taken_name_is_409(
    client: TestClient,
    sample_tournament: SampleTournament,
    users: dict[UserRole, models.User],
):
    response = client.post(
        "/api/teams",
        json={"tournament_id": sample_tournament.tournament.id, "name": "Альфа"},
        headers=bearer(users[UserRole.ADMIN]),
    )

    assert response.status_code == 409
    assert response.json() == {"detail": "Команда с таким названием в турнире уже есть"}


def test_create_team_in_missing_tournament_is_404(
    client: TestClient, users: dict[UserRole, models.User]
):
    response = client.post(
        "/api/teams",
        json={"tournament_id": MISSING_ID, "name": "Дельта"},
        headers=bearer(users[UserRole.ADMIN]),
    )

    assert response.status_code == 404


def test_create_team_with_empty_name_is_422(
    client: TestClient,
    sample_tournament: SampleTournament,
    users: dict[UserRole, models.User],
):
    response = client.post(
        "/api/teams",
        json={"tournament_id": sample_tournament.tournament.id, "name": "   "},
        headers=bearer(users[UserRole.ADMIN]),
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("POST", "/api/teams", {"tournament_id": 1, "name": "Дельта"}),
        ("PATCH", "/api/teams/1", {"name": "Дельта"}),
        ("DELETE", "/api/teams/1", None),
    ],
)
def test_team_changes_need_login(
    client: TestClient, method: str, path: str, body: dict | None
):
    response = client.request(method, path, json=body)

    assert response.status_code == 401


@pytest.mark.parametrize("role", [UserRole.VIEWER, UserRole.OPERATOR])
@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("POST", "/api/teams", {"tournament_id": 1, "name": "Дельта"}),
        ("PATCH", "/api/teams/1", {"name": "Дельта"}),
        ("DELETE", "/api/teams/1", None),
    ],
)
def test_team_changes_forbidden_for_non_admin(
    client: TestClient,
    users: dict[UserRole, models.User],
    role: UserRole,
    method: str,
    path: str,
    body: dict | None,
):
    response = client.request(method, path, json=body, headers=bearer(users[role]))

    assert response.status_code == 403


def test_admin_renames_team(
    client: TestClient,
    sample_tournament: SampleTournament,
    users: dict[UserRole, models.User],
):
    team = sample_tournament.teams["Альфа"]

    response = client.patch(
        f"/api/teams/{team.id}",
        json={"name": "Альфа-2"},
        headers=bearer(users[UserRole.ADMIN]),
    )

    assert response.status_code == 200
    renamed = response.json()
    assert renamed["name"] == "Альфа-2"
    assert renamed["logo_url"] is None
    assert len(renamed["players"]) == 2
    assert client.get(f"/api/teams/{team.id}").json() == renamed


def test_patch_logo_keeps_name(
    client: TestClient,
    sample_tournament: SampleTournament,
    users: dict[UserRole, models.User],
):
    team = sample_tournament.teams["Бета"]

    response = client.patch(
        f"/api/teams/{team.id}",
        json={"logo_url": "/beta.png"},
        headers=bearer(users[UserRole.ADMIN]),
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Бета"
    assert response.json()["logo_url"] == "/beta.png"


def test_rename_team_to_taken_name_is_409(
    client: TestClient,
    sample_tournament: SampleTournament,
    users: dict[UserRole, models.User],
):
    team = sample_tournament.teams["Альфа"]

    response = client.patch(
        f"/api/teams/{team.id}",
        json={"name": "Бета"},
        headers=bearer(users[UserRole.ADMIN]),
    )

    assert response.status_code == 409
    assert response.json() == {"detail": "Команда с таким названием в турнире уже есть"}


def test_clear_team_name_is_422(
    client: TestClient,
    sample_tournament: SampleTournament,
    users: dict[UserRole, models.User],
):
    team = sample_tournament.teams["Альфа"]

    response = client.patch(
        f"/api/teams/{team.id}",
        json={"name": None},
        headers=bearer(users[UserRole.ADMIN]),
    )

    assert response.status_code == 422


def test_patch_missing_team_is_404(
    client: TestClient, users: dict[UserRole, models.User]
):
    response = client.patch(
        f"/api/teams/{MISSING_ID}",
        json={"name": "Дельта"},
        headers=bearer(users[UserRole.ADMIN]),
    )

    assert response.status_code == 404


def test_delete_team_with_matches_is_409(
    client: TestClient,
    sample_tournament: SampleTournament,
    users: dict[UserRole, models.User],
):
    # У Гаммы только запланированный матч, но и он не даёт удалить команду.
    team = sample_tournament.teams["Гамма"]

    response = client.delete(
        f"/api/teams/{team.id}", headers=bearer(users[UserRole.ADMIN])
    )

    assert response.status_code == 409
    assert response.json() == {"detail": "У команды есть матчи, сначала удалите их"}
    assert client.get(f"/api/teams/{team.id}").status_code == 200


def test_admin_deletes_team_without_matches(
    client: TestClient,
    sample_tournament: SampleTournament,
    users: dict[UserRole, models.User],
):
    admin = bearer(users[UserRole.ADMIN])
    team = client.post(
        "/api/teams",
        json={"tournament_id": sample_tournament.tournament.id, "name": "Дельта"},
        headers=admin,
    ).json()
    player = client.post(
        "/api/players",
        json={"team_id": team["id"], "full_name": "Олег Новиков", "number": 5},
        headers=admin,
    ).json()

    response = client.delete(f"/api/teams/{team['id']}", headers=admin)

    assert response.status_code == 204
    assert client.get(f"/api/teams/{team['id']}").status_code == 404
    assert client.get(f"/api/players/{player['id']}").status_code == 404


def test_delete_missing_team_is_404(
    client: TestClient, users: dict[UserRole, models.User]
):
    response = client.delete(
        f"/api/teams/{MISSING_ID}", headers=bearer(users[UserRole.ADMIN])
    )

    assert response.status_code == 404


async def _commit_duplicate_team(tournament_id: int) -> None:
    async with session_maker() as db:
        db.add(models.Team(tournament_id=tournament_id, name="Альфа"))
        await commit_or_409(db=db, detail="Занято")


def test_constraint_violation_becomes_409(sample_tournament: SampleTournament):
    """Если проверку в ручке обогнал параллельный запрос, база всё равно не даст 500."""
    with pytest.raises(HTTPException) as error:
        asyncio.run(_commit_duplicate_team(sample_tournament.tournament.id))

    assert error.value.status_code == 409
    assert error.value.detail == "Занято"
