"""Ручки регистрации, входа, своего аккаунта и смены ролей."""

import asyncio
import uuid
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app import models
from app.auth import MAX_PASSWORD_BYTES, create_access_token
from app.config import settings
from app.models import UserRole
from tests.conftest import SampleTournament, session_maker

TEST_SECRET = "test-secret-only-for-pytest-0123456789"
PASSWORD = "надёжный-пароль"
MISSING_ID = 999_999_999


@pytest.fixture(autouse=True)
def secret_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """Свой ключ, чтобы тесты не зависели от APP_SECRET_KEY на машине."""
    monkeypatch.setattr(settings, "secret_key", TEST_SECRET)


@pytest.fixture
def email() -> Iterator[str]:
    """Почта для регистрации, своя у каждого теста. Пользователь удаляется после."""
    address = f"new-{uuid.uuid4().hex[:12]}@example.com"
    yield address
    asyncio.run(_delete_user_by_email(address))


async def _delete_user_by_email(address: str) -> None:
    async with session_maker() as db:
        await db.execute(delete(models.User).where(models.User.email == address))
        await db.commit()


def bearer(user: models.User) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(user_id=user.id)}"}


def register(client: TestClient, address: str, **changes: object):
    body = {
        "email": address,
        "password": PASSWORD,
        "display_name": "Аня",
        "pd_consent": True,
        **changes,
    }
    return client.post("/api/auth/register", json=body)


def test_register_returns_token_and_viewer(client: TestClient, email: str):
    response = register(client, email.upper())

    assert response.status_code == 201
    data = response.json()
    user = data["user"]
    assert user["email"] == email
    assert user["display_name"] == "Аня"
    assert user["role"] == "viewer"
    assert user["pd_consent_at"]
    assert "password" not in str(data)
    me = client.get(
        "/api/auth/me", headers={"Authorization": f"Bearer {data['access_token']}"}
    )
    assert me.json() == user


def test_register_stores_only_password_hash(client: TestClient, email: str):
    register(client, email)

    password_hash = asyncio.run(_password_hash(email))

    assert password_hash != PASSWORD
    assert password_hash.startswith("$2")


async def _password_hash(address: str) -> str:
    async with session_maker() as db:
        return await db.scalar(
            select(models.User.password_hash).where(models.User.email == address)
        )


def test_register_without_consent_returns_422(client: TestClient, email: str):
    for consent in [{"pd_consent": False}, {"pd_consent": None}]:
        response = register(client, email, **consent)

        assert response.status_code == 422, consent
    body = {"email": email, "password": PASSWORD, "display_name": "Аня"}
    response = client.post("/api/auth/register", json=body)
    assert response.status_code == 422
    assert response.json() == {
        "detail": "Нужно согласие на обработку персональных данных"
    }


def test_register_same_email_returns_409(client: TestClient, email: str):
    register(client, email)

    response = register(client, f"  {email.upper()} ")

    assert response.status_code == 409
    assert response.json() == {"detail": "Эта почта уже зарегистрирована"}


@pytest.mark.parametrize(
    "changes",
    [
        {"password": "1234567"},
        {"password": "я" * (MAX_PASSWORD_BYTES // 2 + 1)},
        {"email": "не почта"},
        {"display_name": "   "},
        {"display_name": "Я" * 51},
    ],
)
def test_register_invalid_data_returns_422(
    client: TestClient, email: str, changes: dict[str, str]
):
    response = register(client, email, **changes)

    assert response.status_code == 422
    assert isinstance(response.json()["detail"], str)


def test_register_accepts_password_of_max_bytes(client: TestClient, email: str):
    response = register(client, email, password="я" * (MAX_PASSWORD_BYTES // 2))

    assert response.status_code == 201


def test_login_with_right_password(client: TestClient, email: str):
    user_id = register(client, email).json()["user"]["id"]

    response = client.post(
        "/api/auth/login", json={"email": email.upper(), "password": PASSWORD}
    )

    assert response.status_code == 200
    assert response.json()["user"]["id"] == user_id
    token = response.json()["access_token"]
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.json()["id"] == user_id


def test_login_with_wrong_password_returns_401(client: TestClient, email: str):
    register(client, email)

    for body in [
        {"email": email, "password": "чужой пароль"},
        {"email": f"nobody-{email}", "password": PASSWORD},
    ]:
        response = client.post("/api/auth/login", json=body)

        assert response.status_code == 401
        assert response.json() == {"detail": "Почта или пароль не подходят"}


def test_me_with_token(client: TestClient, users: dict[UserRole, models.User]):
    viewer = users[UserRole.VIEWER]

    response = client.get("/api/auth/me", headers=bearer(viewer))

    assert response.status_code == 200
    assert response.json()["id"] == viewer.id
    assert response.json()["email"] == viewer.email


def test_me_without_token_returns_401(client: TestClient):
    assert client.get("/api/auth/me").status_code == 401
    assert client.delete("/api/auth/me").status_code == 401


def test_viewer_cannot_list_users(
    client: TestClient, users: dict[UserRole, models.User]
):
    for role in [UserRole.VIEWER, UserRole.OPERATOR]:
        response = client.get("/api/users", headers=bearer(users[role]))

        assert response.status_code == 403, role
    assert client.get("/api/users").status_code == 401


def test_admin_lists_users(client: TestClient, users: dict[UserRole, models.User]):
    response = client.get("/api/users", headers=bearer(users[UserRole.ADMIN]))

    assert response.status_code == 200
    listed = {user["id"]: user for user in response.json()}
    viewer = users[UserRole.VIEWER]
    assert listed[viewer.id]["role"] == "viewer"
    assert "password_hash" not in listed[viewer.id]


def test_admin_changes_role(client: TestClient, users: dict[UserRole, models.User]):
    viewer = users[UserRole.VIEWER]

    response = client.patch(
        f"/api/users/{viewer.id}/role",
        json={"role": "operator"},
        headers=bearer(users[UserRole.ADMIN]),
    )

    assert response.status_code == 200
    assert response.json()["role"] == "operator"
    # Роль берётся из базы при каждом запросе, токен перевыпускать не нужно.
    me = client.get("/api/auth/me", headers=bearer(viewer))
    assert me.json()["role"] == "operator"


def test_admin_cannot_change_own_role(
    client: TestClient, users: dict[UserRole, models.User]
):
    admin = users[UserRole.ADMIN]

    response = client.patch(
        f"/api/users/{admin.id}/role", json={"role": "viewer"}, headers=bearer(admin)
    )

    assert response.status_code == 409


def test_change_role_errors(client: TestClient, users: dict[UserRole, models.User]):
    admin_headers = bearer(users[UserRole.ADMIN])
    viewer = users[UserRole.VIEWER]

    missing = client.patch(
        f"/api/users/{MISSING_ID}/role",
        json={"role": "operator"},
        headers=admin_headers,
    )
    unknown_role = client.patch(
        f"/api/users/{viewer.id}/role", json={"role": "boss"}, headers=admin_headers
    )
    by_operator = client.patch(
        f"/api/users/{viewer.id}/role",
        json={"role": "admin"},
        headers=bearer(users[UserRole.OPERATOR]),
    )

    assert missing.status_code == 404
    assert unknown_role.status_code == 422
    assert by_operator.status_code == 403


def test_delete_account_removes_votes_and_fantasy_teams(
    client: TestClient,
    users: dict[UserRole, models.User],
    sample_tournament: SampleTournament,
):
    viewer = users[UserRole.VIEWER]
    asyncio.run(_add_vote_and_fantasy_team(viewer, sample_tournament))

    response = client.delete("/api/auth/me", headers=bearer(viewer))

    assert response.status_code == 204
    assert asyncio.run(_leftovers(viewer.id)) == (None, None, None)
    assert client.get("/api/auth/me", headers=bearer(viewer)).status_code == 401


async def _add_vote_and_fantasy_team(
    user: models.User, sample: SampleTournament
) -> None:
    async with session_maker() as db:
        db.add(
            models.MvpVote(
                match_id=sample.matches[0].id,
                user_id=user.id,
                player_id=sample.players["Никита Орлов"].id,
            )
        )
        db.add(
            models.FantasyTeam(
                user_id=user.id, tournament_id=sample.tournament.id, name="Мечта"
            )
        )
        await db.commit()


async def _leftovers(user_id: int) -> tuple[object, object, object]:
    async with session_maker() as db:
        return (
            await db.get(models.User, user_id),
            await db.scalar(
                select(models.MvpVote.id).where(models.MvpVote.user_id == user_id)
            ),
            await db.scalar(
                select(models.FantasyTeam.id).where(
                    models.FantasyTeam.user_id == user_id
                )
            ),
        )


def test_swagger_has_bearer_authorize(client: TestClient):
    schema = client.get("/api/openapi.json").json()

    schemes = schema["components"]["securitySchemes"]
    assert schemes["HTTPBearer"] == {"type": "http", "scheme": "bearer"}
    assert {"HTTPBearer": []} in schema["paths"]["/api/auth/me"]["get"]["security"]
    assert {"HTTPBearer": []} in schema["paths"]["/api/users"]["get"]["security"]
