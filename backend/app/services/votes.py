"""Голосование за лучшего игрока матча: когда открыто и кто победил.

Итоги нигде не хранятся, а считаются по голосам из mvp_votes, как счёт
по событиям. Функции здесь чистые: база им не нужна, только уже
загруженные голоса, игроки и журнал смены статусов матча.

    closes_at = voting_closes_at(status=match.status, changes=match.status_changes)
    summary = summarize_votes(
        voted_player_ids=[vote.player_id for vote in votes],
        players=players_by_id,
        closes_at=closes_at,
        now=datetime.now(tz=UTC),
    )
"""

from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta

from app.models import MatchStatus, MatchStatusChange, Player

VOTING_PERIOD = timedelta(hours=24)


@dataclass(frozen=True)
class PlayerVotes:
    """Сколько голосов у одного игрока."""

    player: Player
    votes: int


@dataclass(frozen=True)
class VoteSummary:
    """Итоги голосования по одному матчу."""

    is_open: bool
    closes_at: datetime | None
    """Когда голосование закрывается. Пусто — матч не завершён."""
    results: list[PlayerVotes]
    """По убыванию голосов. Игроков без голосов здесь нет."""
    winner: Player | None
    """Только после закрытия и только если лидер один."""


def voting_closes_at(
    *, status: MatchStatus, changes: Sequence[MatchStatusChange]
) -> datetime | None:
    """Когда закрывается голосование: через сутки после завершения матча.

    Время завершения — последняя запись finished в журнале: если матч
    по ошибке завершили и вернули в игру, считается повторное завершение.
    None — матч сейчас не завершён или в журнале нет отметки о завершении.
    """
    if status != MatchStatus.FINISHED:
        return None
    finished_at = [
        change.changed_at for change in changes if change.status == MatchStatus.FINISHED
    ]
    if not finished_at:
        return None
    return max(finished_at) + VOTING_PERIOD


def is_voting_open(*, closes_at: datetime | None, now: datetime) -> bool:
    return closes_at is not None and now < closes_at


def count_votes(
    *, voted_player_ids: Iterable[int], players: Mapping[int, Player]
) -> list[PlayerVotes]:
    """Голоса по игрокам: больше голосов — выше, при равенстве по имени.

    Голос за игрока, которого нет в players, не считается.
    """
    counts = Counter(voted_player_ids)
    results = [
        PlayerVotes(player=players[player_id], votes=votes)
        for player_id, votes in counts.items()
        if player_id in players
    ]
    results.sort(key=lambda row: (-row.votes, row.player.full_name, row.player.id))
    return results


def pick_winner(results: Sequence[PlayerVotes]) -> Player | None:
    """Лидер голосования. При равенстве первых мест победителя нет."""
    if not results:
        return None
    if len(results) > 1 and results[0].votes == results[1].votes:
        return None
    return results[0].player


def summarize_votes(
    *,
    voted_player_ids: Iterable[int],
    players: Mapping[int, Player],
    closes_at: datetime | None,
    now: datetime,
) -> VoteSummary:
    """Итоги голосования для ответа API."""
    is_open = is_voting_open(closes_at=closes_at, now=now)
    results = count_votes(voted_player_ids=voted_player_ids, players=players)
    # Пока голосование идёт, победителя не объявляем: лидер может смениться.
    is_closed = closes_at is not None and not is_open
    return VoteSummary(
        is_open=is_open,
        closes_at=closes_at,
        results=results,
        winner=pick_winner(results) if is_closed else None,
    )
