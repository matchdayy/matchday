"""Ручки фэнтези-лиги: команда, состав, лиги, рейтинг и журнал.

База настоящая, как в остальных тестах ручек. Фикстура fantasy_cup кладёт
в базу турнир с игроками и турами и удаляет его после теста; фэнтези-команды,
составы и лиги тесты создают через ручки — так, как это делает фронтенд.
"""

import asyncio
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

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
class FantasyCup:
    """Турнир, который положила в базу фикстура fantasy_cup."""

    tournament: models.Tournament
    players: dict[str, models.Player] = field(default_factory=dict)
    """Игроки по короткому имени: А1, Б3 и так далее."""
    open_round: models.Round | None = None
    """Тур 1: дедлайн завтра, в нём завершённый матч Альфа — Бета."""
    past_round: models.Round | None = None
    """Тур 2: дедлайн час назад."""
    other_tournament: models.Tournament | None = None
    """Второй турнир с одним игроком «Чужой»."""

    def ids(self, *names: str) -> list[int]:
        return [self.players[name].id for name in names]


@pytest.fixture
def fantasy_cup() -> Iterator[FantasyCup]:
    """Три команды, восемь игроков с ценами, два тура. Удаляется после теста.

    Цены: А1 10, А2 10, А3 5 (Альфа); Б1 10, Б2 5, Б3 20 (Бета);
    Г1 5, Г2 5 (Гамма). В туре 1 завершённый матч Альфа — Бета:
    гол А1 с передачей А2 на 12-й минуте.
    """
    cup = asyncio.run(_create_cup())
    yield cup
    asyncio.run(_delete_tournament(cup.tournament.id))
    asyncio.run(_delete_tournament(cup.other_tournament.id))


async def _create_cup() -> FantasyCup:
    today = today_utc()

    def tournament(name: str) -> models.Tournament:
        return models.Tournament(
            name=name,
            sport="football",
            start_date=today - timedelta(days=7),
            end_date=today + timedelta(days=7),
        )

    cup = FantasyCup(
        tournament=tournament("Кубок фэнтези"), other_tournament=tournament("Другой")
    )
    teams = {
        name: models.Team(tournament=cup.tournament, name=name)
        for name in ["Альфа", "Бета", "Гамма"]
    }
    stranger_team = models.Team(tournament=cup.other_tournament, name="Чужие")
    for name, team, price in [
        ("А1", "Альфа", 10),
        ("А2", "Альфа", 10),
        ("А3", "Альфа", 5),
        ("Б1", "Бета", 10),
        ("Б2", "Бета", 5),
        ("Б3", "Бета", 20),
        ("Г1", "Гамма", 5),
        ("Г2", "Гамма", 5),
    ]:
        cup.players[name] = models.Player(
            team=teams[team], full_name=name, fantasy_price=price
        )
    cup.players["Чужой"] = models.Player(team=stranger_team, full_name="Чужой")
    now = datetime.now(tz=UTC)
    cup.open_round = models.Round(
        tournament=cup.tournament,
        number=1,
        title="Тур 1",
        deadline=now + timedelta(days=1),
    )
    cup.past_round = models.Round(
        tournament=cup.tournament,
        number=2,
        title="Тур 2",
        deadline=now - timedelta(hours=1),
    )
    match = models.Match(
        tournament=cup.tournament,
        round=cup.open_round,
        home_team=teams["Альфа"],
        away_team=teams["Бета"],
        starts_at=now,
        status=MatchStatus.FINISHED,
    )
    match.events = [
        models.MatchEvent(
            type=MatchEventType.GOAL,
            minute=12,
            player=cup.players["А1"],
            assist_player=cup.players["А2"],
        )
    ]
    async with session_maker() as db:
        db.add_all([cup.tournament, cup.other_tournament, stranger_team])
        db.add_all([*teams.values(), *cup.players.values()])
        db.add_all([cup.open_round, cup.past_round, match])
        await db.commit()
    return cup


VALID_LINEUP = ["А1", "А2", "Б1", "Б2", "Г1"]  # 40 из 50, по две из Альфы и Беты


def create_team(
    client: TestClient, cup: FantasyCup, user: models.User, name: str = "Мои"
) -> dict:
    response = client.post(
        f"/api/tournaments/{cup.tournament.id}/fantasy/my-team",
        json={"name": name},
        headers=bearer(user),
    )
    assert response.status_code == 201, response.text
    return response.json()


def save_lineup(
    client: TestClient, round_id: int, user: models.User, player_ids: list[int]
):
    return client.put(
        f"/api/rounds/{round_id}/fantasy/my-lineup",
        json={"player_ids": player_ids},
        headers=bearer(user),
    )


# ---------- Игроки и своя команда ----------


def test_players_with_prices(client: TestClient, fantasy_cup: FantasyCup):
    response = client.get(
        f"/api/tournaments/{fantasy_cup.tournament.id}/fantasy/players"
    )

    assert response.status_code == 200
    players = response.json()
    assert [player["full_name"] for player in players] == [
        "А1",
        "А2",
        "А3",
        "Б1",
        "Б2",
        "Б3",
        "Г1",
        "Г2",
    ]
    assert players[5]["price"] == 20
    assert players[5]["team"]["name"] == "Бета"


def test_players_of_missing_tournament(client: TestClient):
    response = client.get(f"/api/tournaments/{MISSING_ID}/fantasy/players")

    assert response.status_code == 404


def test_my_team_lifecycle(
    client: TestClient,
    fantasy_cup: FantasyCup,
    users: dict[UserRole, models.User],
):
    viewer = users[UserRole.VIEWER]
    path = f"/api/tournaments/{fantasy_cup.tournament.id}/fantasy/my-team"

    before = client.get(path, headers=bearer(viewer))
    created = create_team(client, fantasy_cup, viewer, name="  Сборная этажа  ")
    after = client.get(path, headers=bearer(viewer))
    again = client.post(path, json={"name": "Ещё одна"}, headers=bearer(viewer))

    assert before.status_code == 404
    assert created["name"] == "Сборная этажа"
    assert created["tournament_id"] == fantasy_cup.tournament.id
    assert created["owner"] == {"id": viewer.id, "display_name": viewer.display_name}
    assert after.json() == created
    assert again.status_code == 409


def test_fantasy_needs_login(client: TestClient, fantasy_cup: FantasyCup):
    tournament_id = fantasy_cup.tournament.id
    round_id = fantasy_cup.open_round.id

    responses = [
        client.get(f"/api/tournaments/{tournament_id}/fantasy/my-team"),
        client.post(
            f"/api/tournaments/{tournament_id}/fantasy/my-team", json={"name": "Х"}
        ),
        client.get(f"/api/rounds/{round_id}/fantasy/my-lineup"),
        client.put(
            f"/api/rounds/{round_id}/fantasy/my-lineup", json={"player_ids": []}
        ),
        client.get(f"/api/tournaments/{tournament_id}/fantasy/my-leagues"),
        client.post(
            f"/api/tournaments/{tournament_id}/fantasy/leagues", json={"name": "Х"}
        ),
        client.post("/api/fantasy/leagues/join", json={"invite_code": "ABCDEFGH"}),
    ]

    assert [response.status_code for response in responses] == [401] * 7


# ---------- Состав ----------


def test_valid_lineup_is_saved(
    client: TestClient,
    fantasy_cup: FantasyCup,
    users: dict[UserRole, models.User],
):
    viewer = users[UserRole.VIEWER]
    round_id = fantasy_cup.open_round.id
    create_team(client, fantasy_cup, viewer)

    missing = client.get(
        f"/api/rounds/{round_id}/fantasy/my-lineup", headers=bearer(viewer)
    )
    saved = save_lineup(client, round_id, viewer, fantasy_cup.ids(*VALID_LINEUP))
    loaded = client.get(
        f"/api/rounds/{round_id}/fantasy/my-lineup", headers=bearer(viewer)
    )

    assert missing.status_code == 404
    assert saved.status_code == 200, saved.text
    body = saved.json()
    assert body["round_id"] == round_id
    assert body["total_price"] == 40
    assert body["locked"] is False
    assert sorted(player["full_name"] for player in body["players"]) == VALID_LINEUP
    assert loaded.json() == body


def test_lineup_can_be_replaced(
    client: TestClient,
    fantasy_cup: FantasyCup,
    users: dict[UserRole, models.User],
):
    viewer = users[UserRole.VIEWER]
    round_id = fantasy_cup.open_round.id
    create_team(client, fantasy_cup, viewer)
    save_lineup(client, round_id, viewer, fantasy_cup.ids(*VALID_LINEUP))

    response = save_lineup(
        client, round_id, viewer, fantasy_cup.ids("А3", "Б2", "Г1", "Г2", "А1")
    )

    assert response.status_code == 200
    assert response.json()["total_price"] == 30
    names = sorted(player["full_name"] for player in response.json()["players"])
    assert names == ["А1", "А3", "Б2", "Г1", "Г2"]


def test_budget_exceeded_is_422(
    client: TestClient,
    fantasy_cup: FantasyCup,
    users: dict[UserRole, models.User],
):
    viewer = users[UserRole.VIEWER]
    create_team(client, fantasy_cup, viewer)

    response = save_lineup(
        client,
        fantasy_cup.open_round.id,
        viewer,
        fantasy_cup.ids("А1", "А2", "Б1", "Б3", "Г1"),
    )

    assert response.status_code == 422
    assert response.json() == {"detail": "Состав стоит 55, а бюджет 50."}


def test_three_players_from_one_team_is_422(
    client: TestClient,
    fantasy_cup: FantasyCup,
    users: dict[UserRole, models.User],
):
    viewer = users[UserRole.VIEWER]
    create_team(client, fantasy_cup, viewer)

    response = save_lineup(
        client,
        fantasy_cup.open_round.id,
        viewer,
        fantasy_cup.ids("А1", "А2", "А3", "Б2", "Г1"),
    )

    assert response.status_code == 422
    detail = response.json()["detail"]
    assert "Из команды «Альфа» выбрано 3 игрока, а можно не больше 2." in detail
    assert "id" not in detail


def test_player_from_other_tournament_is_422(
    client: TestClient,
    fantasy_cup: FantasyCup,
    users: dict[UserRole, models.User],
):
    viewer = users[UserRole.VIEWER]
    create_team(client, fantasy_cup, viewer)

    response = save_lineup(
        client,
        fantasy_cup.open_round.id,
        viewer,
        fantasy_cup.ids("А1", "Б1", "Г1", "Г2", "Чужой"),
    )

    assert response.status_code == 422
    assert response.json() == {"detail": "Чужой не играет в этом турнире."}


def test_lineup_after_deadline_is_409(
    client: TestClient,
    fantasy_cup: FantasyCup,
    users: dict[UserRole, models.User],
):
    viewer = users[UserRole.VIEWER]
    create_team(client, fantasy_cup, viewer)

    response = save_lineup(
        client, fantasy_cup.past_round.id, viewer, fantasy_cup.ids(*VALID_LINEUP)
    )

    assert response.status_code == 409
    assert "Дедлайн тура прошёл" in response.json()["detail"]


def test_lineup_without_fantasy_team_is_404(
    client: TestClient,
    fantasy_cup: FantasyCup,
    users: dict[UserRole, models.User],
):
    response = save_lineup(
        client,
        fantasy_cup.open_round.id,
        users[UserRole.VIEWER],
        fantasy_cup.ids(*VALID_LINEUP),
    )

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Сначала создайте фэнтези-команду в этом турнире"
    }


def test_lineup_of_missing_round_is_404(
    client: TestClient, users: dict[UserRole, models.User]
):
    response = save_lineup(client, MISSING_ID, users[UserRole.VIEWER], [1])

    assert response.status_code == 404
    assert response.json() == {"detail": "Тур не найден"}


# ---------- Лиги ----------


def create_league(
    client: TestClient, cup: FantasyCup, user: models.User, name: str
) -> dict:
    response = client.post(
        f"/api/tournaments/{cup.tournament.id}/fantasy/leagues",
        json={"name": name},
        headers=bearer(user),
    )
    assert response.status_code == 201, response.text
    return response.json()


def join(client: TestClient, user: models.User, code: str):
    return client.post(
        "/api/fantasy/leagues/join",
        json={"invite_code": code},
        headers=bearer(user),
    )


def test_join_league_by_invite_code(
    client: TestClient,
    fantasy_cup: FantasyCup,
    users: dict[UserRole, models.User],
):
    owner, guest = users[UserRole.VIEWER], users[UserRole.OPERATOR]
    create_team(client, fantasy_cup, owner)
    create_team(client, fantasy_cup, guest, name="Гости")
    league = create_league(client, fantasy_cup, owner, "Общежитие")

    # Код можно ввести строчными буквами и с пробелами.
    joined = join(client, guest, f"  {league['invite_code'].lower()} ")
    joined_again = join(client, guest, league["invite_code"])
    my_leagues = client.get(
        f"/api/tournaments/{fantasy_cup.tournament.id}/fantasy/my-leagues",
        headers=bearer(guest),
    )

    assert league["members_count"] == 1
    assert len(league["invite_code"]) == 8
    assert joined.status_code == 200
    assert joined.json() == {**league, "members_count": 2}
    assert joined_again.json() == {**league, "members_count": 2}
    assert my_leagues.json() == [{**league, "members_count": 2}]


def test_join_with_unknown_code_is_404(
    client: TestClient,
    fantasy_cup: FantasyCup,
    users: dict[UserRole, models.User],
):
    create_team(client, fantasy_cup, users[UserRole.VIEWER])

    response = join(client, users[UserRole.VIEWER], "NOSUCH00")

    assert response.status_code == 404
    assert response.json() == {"detail": "Лиги с таким кодом нет"}


def test_league_needs_fantasy_team(
    client: TestClient,
    fantasy_cup: FantasyCup,
    users: dict[UserRole, models.User],
):
    response = client.post(
        f"/api/tournaments/{fantasy_cup.tournament.id}/fantasy/leagues",
        json={"name": "Без команды"},
        headers=bearer(users[UserRole.VIEWER]),
    )
    my_leagues = client.get(
        f"/api/tournaments/{fantasy_cup.tournament.id}/fantasy/my-leagues",
        headers=bearer(users[UserRole.VIEWER]),
    )

    assert response.status_code == 404
    assert my_leagues.json() == []


def test_league_rating_has_only_members(
    client: TestClient,
    fantasy_cup: FantasyCup,
    users: dict[UserRole, models.User],
):
    owner, guest = users[UserRole.VIEWER], users[UserRole.OPERATOR]
    outsider = users[UserRole.ADMIN]
    owner_team = create_team(client, fantasy_cup, owner)
    guest_team = create_team(client, fantasy_cup, guest, name="Гости")
    outsider_team = create_team(client, fantasy_cup, outsider, name="Чужаки")
    league = create_league(client, fantasy_cup, owner, "Общежитие")
    join(client, guest, league["invite_code"])

    league_rating = client.get(f"/api/fantasy/leagues/{league['id']}/rating")
    tournament_rating = client.get(
        f"/api/tournaments/{fantasy_cup.tournament.id}/fantasy/rating"
    )

    assert league_rating.status_code == 200
    assert [row["fantasy_team"] for row in league_rating.json()] == [
        owner_team,
        guest_team,
    ]
    assert [row["position"] for row in league_rating.json()] == [1, 2]
    tournament_teams = [row["fantasy_team"]["id"] for row in tournament_rating.json()]
    assert tournament_teams == [owner_team["id"], guest_team["id"], outsider_team["id"]]


def test_missing_league_rating_is_404(client: TestClient):
    response = client.get(f"/api/fantasy/leagues/{MISSING_ID}/rating")

    assert response.status_code == 404


# ---------- Очки: состав → закрытие тура → рейтинг и журнал ----------


def test_points_after_round_close(
    client: TestClient,
    fantasy_cup: FantasyCup,
    users: dict[UserRole, models.User],
):
    viewer, operator = users[UserRole.VIEWER], users[UserRole.OPERATOR]
    round_id = fantasy_cup.open_round.id
    scorer_team = create_team(client, fantasy_cup, viewer)
    bench_team = create_team(client, fantasy_cup, operator, name="Запасные")
    save_lineup(client, round_id, viewer, fantasy_cup.ids(*VALID_LINEUP))
    save_lineup(
        client, round_id, operator, fantasy_cup.ids("А3", "Б2", "Б3", "Г1", "Г2")
    )

    closed = client.post(
        f"/api/rounds/{round_id}/close", headers=bearer(users[UserRole.ADMIN])
    )
    rating = client.get(f"/api/tournaments/{fantasy_cup.tournament.id}/fantasy/rating")
    journal = client.get(f"/api/fantasy/teams/{scorer_team['id']}/points")
    round_journal = client.get(
        f"/api/fantasy/teams/{scorer_team['id']}/points",
        params={"round_id": round_id},
    )
    other_round_journal = client.get(
        f"/api/fantasy/teams/{scorer_team['id']}/points",
        params={"round_id": fantasy_cup.past_round.id},
    )
    locked = client.get(
        f"/api/rounds/{round_id}/fantasy/my-lineup", headers=bearer(viewer)
    )

    assert closed.status_code == 200
    # Гол А1 (4) и передача А2 (3); «сыграл» по 1 у А1, А2, Б1, Б2.
    # У второй команды «сыграл» у А3, Б2, Б3: Гамма в туре не играла.
    assert rating.json() == [
        {
            "position": 1,
            "fantasy_team": scorer_team,
            "points": 11,
            "last_round_points": 11,
        },
        {
            "position": 2,
            "fantasy_team": bench_team,
            "points": 3,
            "last_round_points": 3,
        },
    ]
    entries = journal.json()
    assert [(e["player"]["full_name"], e["reason"], e["points"]) for e in entries] == [
        ("А1", "goal", 4),
        ("А2", "assist", 3),
        ("А1", "played", 1),
        ("А2", "played", 1),
        ("Б1", "played", 1),
        ("Б2", "played", 1),
    ]
    assert entries[0]["minute"] == 12
    assert entries[0]["round_id"] == round_id
    assert entries[2]["event_id"] is None
    assert round_journal.json() == entries
    assert other_round_journal.json() == []
    assert locked.json()["locked"] is True


def test_journal_of_missing_team_is_404(client: TestClient):
    response = client.get(f"/api/fantasy/teams/{MISSING_ID}/points")

    assert response.status_code == 404
