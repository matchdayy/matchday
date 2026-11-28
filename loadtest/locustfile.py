"""Нагрузочный тест: зрители смотрят турнир.

Виртуальный зритель по очереди открывает список турниров, таблицу,
бомбардиров и один из матчей, между страницами думает 1–3 секунды
и начинает заново. Как запускать — loadtest/README.md.

Адреса с номерами сгруппированы (name=...), чтобы в отчёте была одна
строка на ручку, а не по строке на каждый турнир и матч.
"""

import random

from locust import HttpUser, SequentialTaskSet, between, task


class WatchTournament(SequentialTaskSet):
    """Один проход зрителя: турниры → таблица → бомбардиры → матч."""

    tournament_id: int | None = None

    @task
    def open_tournaments(self) -> None:
        with self.client.get(
            "/api/tournaments", name="/api/tournaments", catch_response=True
        ) as response:
            tournaments = response.json() if response.ok else []
            if response.ok and not tournaments:
                # Пустая база — замер бессмысленный, пусть это будет видно в отчёте.
                response.failure("Нет турниров: загрузите данные python -m app.seed")
        if not tournaments:
            self.interrupt(reschedule=True)
        self.tournament_id = random.choice(tournaments)["id"]

    @task
    def open_table(self) -> None:
        self.client.get(
            f"/api/tournaments/{self.tournament_id}/table",
            name="/api/tournaments/[id]/table",
        )

    @task
    def open_scorers(self) -> None:
        self.client.get(
            f"/api/tournaments/{self.tournament_id}/scorers",
            name="/api/tournaments/[id]/scorers",
        )

    @task
    def open_match(self) -> None:
        # Зритель видит список матчей турнира и открывает один из них.
        response = self.client.get(
            f"/api/tournaments/{self.tournament_id}/matches",
            name="/api/tournaments/[id]/matches",
        )
        matches = response.json() if response.ok else []
        if matches:
            match_id = random.choice(matches)["id"]
            self.client.get(f"/api/matches/{match_id}", name="/api/matches/[id]")


class Viewer(HttpUser):
    """Зритель без входа: только читает."""

    wait_time = between(1, 3)
    tasks = [WatchTournament]
