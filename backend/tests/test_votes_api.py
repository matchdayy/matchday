"""Ручки голосования за лучшего игрока матча.

Завершённый матч фикстуры sample_tournament (Альфа — Бета) записан в базу
без журнала смены статусов. Когда матч завершился, каждый тест задаёт
сам через finish_match — от этого зависит, открыто ли голосование.
"""

import asyncio
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update

from app import models
from app.auth import create_access_token
from app.config import settings
from app.models import MatchStatus, UserRole
from tests.conftest import SampleTournament, session_maker

TEST_SECRET = "test-secret-only-for-pytest-0123456789"
MISSING_ID = 999_999_999


@pytest.fixture(autouse=True)
def secret_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """Свой ключ, чтобы тесты не зависели от APP_SECRET_KEY на машине."""
    monkeypatch.setattr(settings, "secret_key", TEST_SECRET)


def bearer(user: models.User) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(user_id=user.id)}"}


def finish_match(match: models.Match, hours_ago: float) -> datetime:
    """Пишет в журнал, что матч завершился hours_ago часов назад."""
    finished_at = datetime.now(tz=UTC) - timedelta(hours=hours_ago)
    asyncio.run(_add_status_change(match.id, MatchStatus.FINISHED, finished_at))
    return finished_at


async def _add_status_change(match_id: int, status: MatchStatus, at: datetime) -> None:
    async with session_maker() as db:
        db.add(
            models.MatchStatusChange(match_id=match_id, status=status, changed_at=at)
        )
        await db.commit()


def votes_url(match: models.Match) -> str:
    return f"/api/matches/{match.id}/votes"


def test_vote_accepted(
    client: TestClient,
    sample_tournament: SampleTournament,
    users: dict[UserRole, models.User],
):
    match = sample_tournament.matches[0]
    orlov = sample_tournament.players["Никита Орлов"]
    finished_at = finish_match(match, hours_ago=1)
    viewer = users[UserRole.VIEWER]

    response = client.post(
        votes_url(match), json={"player_id": orlov.id}, headers=bearer(viewer)
    )

    assert response.status_code == 201
    data = response.json()
    assert data["match_id"] == match.id
    assert data["is_open"] is True
    closes_at = datetime.fromisoformat(data["closes_at"])
    assert closes_at == finished_at + timedelta(hours=24)
    assert data["my_vote_player_id"] == orlov.id
    assert data["results"] == [
        {
            "player": {
                "id": orlov.id,
                "full_name": "Никита Орлов",
                "number": 9,
                "position": None,
            },
            "team_id": sample_tournament.teams["Альфа"].id,
            "votes": 1,
        }
    ]
    assert data["winner"] is None


def test_get_votes_shows_my_vote_only_to_me(
    client: TestClient,
    sample_tournament: SampleTournament,
    users: dict[UserRole, models.User],
):
    match = sample_tournament.matches[0]
    zaitsev = sample_tournament.players["Павел Зайцев"]
    finish_match(match, hours_ago=1)
    viewer = users[UserRole.VIEWER]
    client.post(
        votes_url(match), json={"player_id": zaitsev.id}, headers=bearer(viewer)
    )

    mine = client.get(votes_url(match), headers=bearer(viewer))
    guest = client.get(votes_url(match))
    other = client.get(votes_url(match), headers=bearer(users[UserRole.OPERATOR]))

    assert mine.json()["my_vote_player_id"] == zaitsev.id
    assert guest.status_code == 200
    assert guest.json()["my_vote_player_id"] is None
    assert other.json()["my_vote_player_id"] is None
    assert guest.json()["results"][0]["votes"] == 1


def test_second_vote_returns_409(
    client: TestClient,
    sample_tournament: SampleTournament,
    users: dict[UserRole, models.User],
):
    match = sample_tournament.matches[0]
    finish_match(match, hours_ago=1)
    headers = bearer(users[UserRole.VIEWER])
    client.post(
        votes_url(match),
        json={"player_id": sample_tournament.players["Никита Орлов"].id},
        headers=headers,
    )

    response = client.post(
        votes_url(match),
        json={"player_id": sample_tournament.players["Павел Зайцев"].id},
        headers=headers,
    )

    assert response.status_code == 409
    results = client.get(votes_url(match)).json()["results"]
    assert [row["votes"] for row in results] == [1]


def test_vote_in_live_match_returns_409(
    client: TestClient,
    sample_tournament: SampleTournament,
    users: dict[UserRole, models.User],
):
    live = sample_tournament.matches[1]

    response = client.post(
        votes_url(live),
        json={"player_id": sample_tournament.players["Павел Зайцев"].id},
        headers=bearer(users[UserRole.VIEWER]),
    )

    assert response.status_code == 409
    assert client.get(votes_url(live)).json()["closes_at"] is None


def test_vote_after_24_hours_returns_409(
    client: TestClient,
    sample_tournament: SampleTournament,
    users: dict[UserRole, models.User],
):
    match = sample_tournament.matches[0]
    finish_match(match, hours_ago=25)

    response = client.post(
        votes_url(match),
        json={"player_id": sample_tournament.players["Никита Орлов"].id},
        headers=bearer(users[UserRole.VIEWER]),
    )

    assert response.status_code == 409
    assert client.get(votes_url(match)).json()["is_open"] is False


def test_vote_for_player_of_other_team_returns_422(
    client: TestClient,
    sample_tournament: SampleTournament,
    users: dict[UserRole, models.User],
):
    match = sample_tournament.matches[0]
    finish_match(match, hours_ago=1)
    stranger = asyncio.run(_add_player(sample_tournament.teams["Гамма"]))

    for player_id in [stranger.id, MISSING_ID]:
        response = client.post(
            votes_url(match),
            json={"player_id": player_id},
            headers=bearer(users[UserRole.VIEWER]),
        )

        assert response.status_code == 422, player_id


async def _add_player(team: models.Team) -> models.Player:
    async with session_maker() as db:
        player = models.Player(team_id=team.id, full_name="Иван Чужой", number=5)
        db.add(player)
        await db.commit()
    return player


def test_vote_without_login_returns_401(
    client: TestClient, sample_tournament: SampleTournament
):
    match = sample_tournament.matches[0]
    finish_match(match, hours_ago=1)

    response = client.post(
        votes_url(match),
        json={"player_id": sample_tournament.players["Никита Орлов"].id},
    )

    assert response.status_code == 401


def test_missing_match_returns_404(
    client: TestClient, users: dict[UserRole, models.User]
):
    url = f"/api/matches/{MISSING_ID}/votes"

    get_response = client.get(url)
    post_response = client.post(
        url, json={"player_id": 1}, headers=bearer(users[UserRole.VIEWER])
    )

    assert get_response.status_code == 404
    assert get_response.json() == {"detail": "Матч не найден"}
    assert post_response.status_code == 404


def test_winner_after_closing(
    client: TestClient,
    sample_tournament: SampleTournament,
    users: dict[UserRole, models.User],
):
    match = sample_tournament.matches[0]
    orlov = sample_tournament.players["Никита Орлов"]
    zaitsev = sample_tournament.players["Павел Зайцев"]
    finish_match(match, hours_ago=1)
    votes = {UserRole.VIEWER: orlov, UserRole.OPERATOR: orlov, UserRole.ADMIN: zaitsev}
    for role, player in votes.items():
        client.post(
            votes_url(match), json={"player_id": player.id}, headers=bearer(users[role])
        )
    assert client.get(votes_url(match)).json()["winner"] is None

    asyncio.run(_move_finish_back(match.id, hours=24))
    data = client.get(votes_url(match)).json()

    assert data["is_open"] is False
    assert [row["votes"] for row in data["results"]] == [2, 1]
    assert data["winner"]["id"] == orlov.id


def test_no_winner_on_tie_after_closing(
    client: TestClient,
    sample_tournament: SampleTournament,
    users: dict[UserRole, models.User],
):
    match = sample_tournament.matches[0]
    orlov = sample_tournament.players["Никита Орлов"]
    zaitsev = sample_tournament.players["Павел Зайцев"]
    finish_match(match, hours_ago=1)
    votes = {UserRole.VIEWER: orlov, UserRole.OPERATOR: zaitsev}
    for role, player in votes.items():
        client.post(
            votes_url(match), json={"player_id": player.id}, headers=bearer(users[role])
        )

    asyncio.run(_move_finish_back(match.id, hours=24))
    data = client.get(votes_url(match)).json()

    assert data["is_open"] is False
    assert data["winner"] is None
    assert {row["player"]["id"] for row in data["results"]} == {orlov.id, zaitsev.id}


async def _move_finish_back(match_id: int, hours: int) -> None:
    """Сдвигает завершение матча в прошлое: так тест «проматывает» сутки."""
    async with session_maker() as db:
        await db.execute(
            update(models.MatchStatusChange)
            .where(models.MatchStatusChange.match_id == match_id)
            .values(
                changed_at=models.MatchStatusChange.changed_at - timedelta(hours=hours)
            )
        )
        await db.commit()
