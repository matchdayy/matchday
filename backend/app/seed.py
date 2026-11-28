"""Загрузка турнира из JSON-фикстуры в базу.

    docker compose exec backend python -m app.seed
    docker compose exec backend python -m app.seed --reset
    docker compose exec backend python -m app.seed --fixture fixtures/tournament.json

Без --fixture грузится демо-турнир из fixtures/demo.json. Повторный запуск
ничего не дублирует: турнир с таким названием уже есть — он пропускается.
С --reset турнир (и демо-пользователи фикстуры) сначала удаляются, потом
загружаются заново. Другие турниры в базе не трогаются.

Формат фикстуры — как в fixtures/demo.json. Команды в матчах записаны
по названию, игроки в событиях — по имени. Имя ищется только среди двух
команд матча, чтобы однофамильцы из других команд не путались. Автогол —
событие "goal" с "own_goal": true и без передачи.

Необязательные ключи:

- "rounds": [{"number": 1, "title": "Тур 1"}] и "round": 1 у матча.
  Если туров в фикстуре нет, они нарезаются по календарным неделям матчей.
  Дедлайн тура — за час до его первого матча. Туры не закрываются:
  закрывает их администратор, тогда же начисляются фэнтези-очки.
- "fantasy_price" у игрока. Если нет — цена считается по позиции и голам
  с передачами из фикстуры.
- "users": демо-пользователи. Пароль им берётся из переменной окружения
  APP_DEMO_PASSWORD и в репозитории не хранится. Нет переменной —
  пользователи не создаются, турнир грузится как обычно.
- "shift_dates_to_now": true — даты в фикстуре условные. Весь календарь
  сдвигается так, чтобы идущий матч начался LIVE_MATCH_AGE назад: в демо
  всегда есть прошедшие матчи, идущий и будущие, сколько бы времени
  ни прошло. У настоящего турнира этого ключа нет, даты остаются как есть.

Счёт не загружается и не хранится: он посчитается по событиям «гол».
"""

import argparse
import asyncio
import json
import os
import sys
from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import MAX_PASSWORD_BYTES, hash_password
from app.cli import MIN_PASSWORD_LENGTH
from app.database import async_session, engine
from app.models import (
    Match,
    MatchEvent,
    MatchEventType,
    MatchStatus,
    Player,
    Round,
    Team,
    Tournament,
    User,
    UserRole,
)
from app.services.match_clock import record_status_change

BACKEND_DIR = Path(__file__).resolve().parent.parent
DEFAULT_FIXTURE = BACKEND_DIR / "fixtures" / "demo.json"
DEMO_PASSWORD_ENV = "APP_DEMO_PASSWORD"

# Идущий демо-матч начался столько времени назад: на табло 36-я минута,
# а последнее событие в фикстуре — на 29-й.
LIVE_MATCH_AGE = timedelta(minutes=35)
DEADLINE_BEFORE_FIRST_MATCH = timedelta(hours=1)

# Журнал смен статуса для сыгранных матчей, чтобы работало игровое время:
# первый тайм 45 минут, перерыв 15, второй тайм 45. Минуты от начала матча.
FIRST_HALF_END = timedelta(minutes=45)
SECOND_HALF_START = timedelta(minutes=60)
FULL_TIME = timedelta(minutes=105)

# Стартовая цена в фэнтези по позиции. Позиции в фикстурах пишут
# по-разному, поэтому понимаем и сокращения, и русские слова.
# Цены подобраны под правила: состав из 5 игроков в лимит 50, то есть
# в среднем 10 за игрока. Сильные нападающие с голами стоят дороже,
# и собрать «всех лучших» в лимит нельзя — иначе лимит ничего не решает.
POSITION_BASE_PRICE = {
    "gk": 6,
    "вратарь": 6,
    "def": 7,
    "df": 7,
    "защитник": 7,
    "mid": 9,
    "mf": 9,
    "полузащитник": 9,
    "fwd": 10,
    "fw": 10,
    "нападающий": 10,
}
DEFAULT_BASE_PRICE = 8
MIN_MINUTE, MAX_MINUTE = 0, 150  # как ck_match_events_minute_range
MIN_FANTASY_PRICE = 1  # как ck_players_fantasy_price_range
MAX_FANTASY_PRICE = 20


class SeedError(Exception):
    """Фикстура не загружается. Сообщение показывается без трассировки."""


@dataclass
class SeedReport:
    """Что сделала загрузка."""

    tournament_name: str
    loaded: bool = False
    """Турнир загружен сейчас. False — он уже был в базе."""
    teams: int = 0
    players: int = 0
    matches: int = 0
    events: int = 0
    rounds: int = 0
    users_created: list[str] = field(default_factory=list)
    users_existing: list[str] = field(default_factory=list)
    users_skipped_reason: str | None = None
    """Почему демо-пользователи не созданы. None — создавать было некого или создали."""

    def lines(self) -> list[str]:
        """Итог для вывода в терминал."""
        if self.loaded:
            totals = (
                f"Турниров: 1, команд: {self.teams}, игроков: {self.players}, "
                f"матчей: {self.matches}, событий: {self.events}, туров: {self.rounds}"
            )
            lines = [f"Турнир «{self.tournament_name}» загружен.", totals]
        else:
            lines = [
                f"Турнир «{self.tournament_name}» уже загружен, пропускаю. "
                + "Загрузить заново: --reset"
            ]
        if self.users_created:
            lines.append("Созданы пользователи: " + ", ".join(self.users_created))
        if self.users_existing:
            lines.append("Пользователи уже есть: " + ", ".join(self.users_existing))
        if self.users_skipped_reason:
            lines.append(f"Демо-пользователи не созданы: {self.users_skipped_reason}")
        return lines


def read_fixture(path: Path) -> dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise SeedError(f"Файл {path} не найден") from None
    except json.JSONDecodeError as error:
        raise SeedError(f"{path}: это не JSON ({error})") from None


async def load_fixture(
    db: AsyncSession,
    *,
    fixture: dict[str, Any],
    reset: bool,
    demo_password: str | None,
    now: datetime,
) -> SeedReport:
    """Загружает фикстуру одной транзакцией: упало — в базе ничего не осталось."""
    name = fixture["tournament"]["name"]
    report = SeedReport(tournament_name=name)
    emails = [user["email"].strip().lower() for user in fixture.get("users", [])]
    if reset:
        await db.execute(delete(Tournament).where(Tournament.name == name))
        if emails:
            await db.execute(delete(User).where(User.email.in_(emails)))
    if await db.scalar(select(Tournament.id).where(Tournament.name == name)) is None:
        tournament = build_tournament(fixture=fixture, now=now)
        db.add(tournament)
        _count(report=report, tournament=tournament)
    await _add_users(
        db, users=fixture.get("users", []), password=demo_password, report=report
    )
    await db.commit()
    return report


def _count(*, report: SeedReport, tournament: Tournament) -> None:
    report.loaded = True
    report.teams = len(tournament.teams)
    report.players = sum(len(team.players) for team in tournament.teams)
    report.matches = len(tournament.matches)
    report.events = sum(len(match.events) for match in tournament.matches)
    report.rounds = len(tournament.rounds)


def build_tournament(*, fixture: dict[str, Any], now: datetime) -> Tournament:
    """Собирает турнир со всем содержимым в памяти, без обращений к базе."""
    shift = _date_shift(fixture=fixture, now=now)
    info = fixture["tournament"]
    tournament = Tournament(
        name=info["name"],
        sport=info["sport"],
        # Сдвигаем границы дня целиком, чтобы все матчи остались внутри дат турнира.
        start_date=_shift_date(value=info["start_date"], at=time.min, shift=shift),
        end_date=_shift_date(value=info["end_date"], at=time.max, shift=shift),
    )
    teams = _build_teams(tournament=tournament, teams=fixture["teams"])
    round_numbers: dict[Match, int | None] = {}
    for match_data in fixture["matches"]:
        match = _build_match(
            tournament=tournament, data=match_data, teams=teams, shift=shift
        )
        round_numbers[match] = match_data.get("round")
    _build_rounds(tournament=tournament, fixture=fixture, round_numbers=round_numbers)
    _set_fantasy_prices(tournament=tournament, teams=fixture["teams"])
    return tournament


def _date_shift(*, fixture: dict[str, Any], now: datetime) -> timedelta:
    if not fixture.get("shift_dates_to_now"):
        return timedelta(0)
    live = [m for m in fixture["matches"] if m["status"] in ("live", "paused")]
    if not live:
        raise SeedError("shift_dates_to_now: в фикстуре нет идущего матча")
    live_start = _parse_datetime(live[0]["starts_at"])
    return now.replace(second=0, microsecond=0) - LIVE_MATCH_AGE - live_start


def _shift_date(*, value: str, at: time, shift: timedelta) -> date:
    moment = datetime.combine(date.fromisoformat(value), at, tzinfo=UTC)
    return (moment + shift).date()


def _parse_datetime(value: str) -> datetime:
    moment = datetime.fromisoformat(value)
    if moment.tzinfo is None:
        raise SeedError(f"У времени {value} нет часового пояса, например Z в конце")
    return moment


def _build_teams(
    *, tournament: Tournament, teams: list[dict[str, Any]]
) -> dict[str, Team]:
    """Команды с игроками, по названию команды."""
    built: dict[str, Team] = {}
    for team_data in teams:
        team = Team(tournament=tournament, name=team_data["name"])
        built[team.name] = team
        names = [player["full_name"] for player in team_data["players"]]
        for full_name, count in Counter(names).items():
            if count > 1:
                raise SeedError(f"В команде {team.name} два игрока «{full_name}»")
        for player_data in team_data["players"]:
            Player(
                team=team,
                full_name=player_data["full_name"],
                position=player_data.get("position"),
                number=player_data.get("number"),
            )
    return built


def _build_match(
    *,
    tournament: Tournament,
    data: dict[str, Any],
    teams: dict[str, Team],
    shift: timedelta,
) -> Match:
    home, away = data["home"], data["away"]
    for team_name in (home, away):
        if team_name not in teams:
            raise SeedError(f"Команда «{team_name}» не найдена в турнире")
    match = Match(
        tournament=tournament,
        home_team=teams[home],
        away_team=teams[away],
        starts_at=_parse_datetime(data["starts_at"]) + shift,
        venue=data.get("venue"),
        status=MatchStatus.SCHEDULED,
    )
    _add_status_history(match=match, status=_match_status(data["status"]))
    match_players = {
        name: {player.full_name: player for player in teams[name].players}
        for name in (home, away)
    }
    match.events = [
        _build_event(data=event, players=match_players, label=f"{home} — {away}")
        for event in data.get("events", [])
    ]
    return match


def _match_status(value: str) -> MatchStatus:
    try:
        return MatchStatus(value)
    except ValueError:
        raise SeedError(f"Неизвестный статус матча «{value}»") from None


def _add_status_history(*, match: Match, status: MatchStatus) -> None:
    """Журнал смен статуса, по которому считается игровое время."""
    start = match.starts_at
    steps: list[tuple[MatchStatus, timedelta]] = []
    if status in (MatchStatus.LIVE, MatchStatus.PAUSED, MatchStatus.FINISHED):
        steps.append((MatchStatus.LIVE, timedelta(0)))
    if status in (MatchStatus.PAUSED, MatchStatus.FINISHED):
        steps.append((MatchStatus.PAUSED, FIRST_HALF_END))
    if status == MatchStatus.FINISHED:
        steps += [
            (MatchStatus.LIVE, SECOND_HALF_START),
            (MatchStatus.FINISHED, FULL_TIME),
        ]
    for step_status, offset in steps:
        record_status_change(match=match, status=step_status, at=start + offset)
    match.status = status


def _build_event(
    *, data: dict[str, Any], players: dict[str, dict[str, Player]], label: str
) -> MatchEvent:
    try:
        event_type = MatchEventType(data["type"])
    except ValueError:
        raise SeedError(f"Неизвестный тип события «{data['type']}»") from None
    own_goal = bool(data.get("own_goal"))
    assist_name = data.get("assist")
    if own_goal and (event_type != MatchEventType.GOAL or assist_name):
        raise SeedError(f"Автогол бывает только у гола и без передачи: {label}")
    if assist_name and event_type != MatchEventType.GOAL:
        raise SeedError(f"Передача бывает только у гола: {label}")
    if not MIN_MINUTE <= data["minute"] <= MAX_MINUTE:
        raise SeedError(f"Минута {data['minute']} вне 0–150: {label}")
    return MatchEvent(
        type=event_type,
        minute=data["minute"],
        player=_find_player(name=data["player"], players=players, label=label),
        assist_player=(
            _find_player(name=assist_name, players=players, label=label)
            if assist_name
            else None
        ),
        is_own_goal=own_goal,
    )


def _find_player(
    *, name: str, players: dict[str, dict[str, Player]], label: str
) -> Player:
    """Игрок по имени — только среди двух команд матча."""
    found = [team[name] for team in players.values() if name in team]
    if not found:
        raise SeedError(f"Игрок «{name}» не найден в матче {label}")
    if len(found) > 1:
        raise SeedError(f"Игрок «{name}» есть в обеих командах матча {label}")
    return found[0]


def _build_rounds(
    *,
    tournament: Tournament,
    fixture: dict[str, Any],
    round_numbers: dict[Match, int | None],
) -> None:
    if fixture.get("rounds"):
        rounds = _rounds_from_fixture(
            tournament=tournament, fixture=fixture, round_numbers=round_numbers
        )
    else:
        rounds = _rounds_by_week(tournament=tournament)
    for round_ in rounds:
        if not round_.matches:
            raise SeedError(f"В туре «{round_.title}» нет матчей")
        first_start = min(match.starts_at for match in round_.matches)
        round_.deadline = first_start - DEADLINE_BEFORE_FIRST_MATCH


def _rounds_from_fixture(
    *,
    tournament: Tournament,
    fixture: dict[str, Any],
    round_numbers: dict[Match, int | None],
) -> list[Round]:
    rounds = {
        data["number"]: Round(
            tournament=tournament, number=data["number"], title=data["title"]
        )
        for data in fixture["rounds"]
    }
    for match, number in round_numbers.items():
        if number is None:
            continue
        if number not in rounds:
            raise SeedError(f"Тура {number} нет в списке rounds")
        match.round = rounds[number]
    return list(rounds.values())


def _rounds_by_week(*, tournament: Tournament) -> list[Round]:
    """Тур — календарная неделя (понедельник–воскресенье по UTC), в которую сыграны матчи."""
    rounds: dict[tuple[int, int], Round] = {}
    for match in sorted(tournament.matches, key=lambda m: m.starts_at):
        week = match.starts_at.astimezone(UTC).isocalendar()[:2]
        if week not in rounds:
            number = len(rounds) + 1
            rounds[week] = Round(
                tournament=tournament, number=number, title=f"Тур {number}"
            )
        match.round = rounds[week]
    return list(rounds.values())


def fantasy_price(*, position: str | None, goals: int, assists: int) -> int:
    """Цена игрока: база по позиции, +2 за гол, +1 за передачу, от 1 до 20."""
    base = POSITION_BASE_PRICE.get((position or "").strip().lower(), DEFAULT_BASE_PRICE)
    price = base + 2 * goals + assists
    return max(MIN_FANTASY_PRICE, min(price, MAX_FANTASY_PRICE))


def _set_fantasy_prices(*, tournament: Tournament, teams: list[dict[str, Any]]) -> None:
    explicit = {
        (team["name"], player["full_name"]): player["fantasy_price"]
        for team in teams
        for player in team["players"]
        if player.get("fantasy_price") is not None
    }
    for (team_name, full_name), price in explicit.items():
        if not MIN_FANTASY_PRICE <= price <= MAX_FANTASY_PRICE:
            raise SeedError(f"Цена «{full_name}» ({team_name}) вне 1–20: {price}")
    goals: Counter[int] = Counter()
    assists: Counter[int] = Counter()
    for match in tournament.matches:
        for event in match.events:
            if event.type == MatchEventType.GOAL and not event.is_own_goal:
                goals[id(event.player)] += 1
            if event.assist_player is not None:
                assists[id(event.assist_player)] += 1
    for team in tournament.teams:
        for player in team.players:
            player.fantasy_price = explicit.get(
                (team.name, player.full_name)
            ) or fantasy_price(
                position=player.position,
                goals=goals[id(player)],
                assists=assists[id(player)],
            )


async def _add_users(
    db: AsyncSession,
    *,
    users: list[dict[str, Any]],
    password: str | None,
    report: SeedReport,
) -> None:
    """Демо-пользователи: создаются, только если задан пароль, и не дублируются."""
    if not users:
        return
    if not password:
        report.users_skipped_reason = f"не задана переменная {DEMO_PASSWORD_ENV}"
        return
    if len(password) < MIN_PASSWORD_LENGTH:
        raise SeedError(f"{DEMO_PASSWORD_ENV} короче {MIN_PASSWORD_LENGTH} символов")
    if len(password.encode()) > MAX_PASSWORD_BYTES:
        raise SeedError(f"{DEMO_PASSWORD_ENV} длиннее {MAX_PASSWORD_BYTES} байт")
    password_hash = hash_password(password)
    for data in users:
        email = data["email"].strip().lower()
        if await db.scalar(select(User.id).where(User.email == email)) is not None:
            report.users_existing.append(email)
            continue
        db.add(
            User(
                email=email,
                display_name=data["display_name"],
                password_hash=password_hash,
                role=UserRole(data["role"]),
                pd_consent_at=datetime.now(tz=UTC),
            )
        )
        report.users_created.append(email)


def resolve_fixture_path(value: str | None) -> Path:
    """Путь к фикстуре: как указан, а если такого нет — относительно backend/."""
    if value is None:
        return DEFAULT_FIXTURE
    path = Path(value)
    if path.is_absolute() or path.exists():
        return path
    return BACKEND_DIR / path


async def _seed_once(*, fixture: dict[str, Any], reset: bool) -> SeedReport:
    try:
        async with async_session() as db:
            return await load_fixture(
                db,
                fixture=fixture,
                reset=reset,
                demo_password=os.environ.get(DEMO_PASSWORD_ENV),
                now=datetime.now(tz=UTC),
            )
    finally:
        # Соединения пула привязаны к циклу asyncio.run: закрываем их,
        # пока цикл жив, иначе asyncpg ругается при выходе.
        await engine.dispose()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m app.seed", description="Загрузить турнир из JSON-фикстуры"
    )
    parser.add_argument(
        "--fixture", help="путь к JSON-файлу, по умолчанию fixtures/demo.json"
    )
    parser.add_argument(
        "--reset", action="store_true", help="удалить турнир и загрузить заново"
    )
    return parser


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    try:
        fixture = read_fixture(resolve_fixture_path(args.fixture))
        report = asyncio.run(_seed_once(fixture=fixture, reset=args.reset))
    except SeedError as error:
        sys.exit(f"Ошибка: {error}")
    print("\n".join(report.lines()))


if __name__ == "__main__":
    main()
