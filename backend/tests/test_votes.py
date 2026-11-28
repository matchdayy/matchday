"""Итоги голосования и время его закрытия: чистые функции, без базы."""

from datetime import UTC, datetime, timedelta

from app.models import MatchStatus, MatchStatusChange, Player
from app.services.votes import (
    count_votes,
    is_voting_open,
    pick_winner,
    summarize_votes,
    voting_closes_at,
)

FINISHED_AT = datetime(2026, 11, 12, 19, 30, tzinfo=UTC)
CLOSES_AT = FINISHED_AT + timedelta(hours=24)

orlov = Player(id=9, team_id=1, full_name="Никита Орлов")
belov = Player(id=8, team_id=1, full_name="Артём Белов")
zaitsev = Player(id=1, team_id=2, full_name="Павел Зайцев")
PLAYERS = {player.id: player for player in [orlov, belov, zaitsev]}


def change(status: MatchStatus, at: datetime) -> MatchStatusChange:
    return MatchStatusChange(status=status, changed_at=at)


def test_closes_day_after_finish():
    changes = [
        change(MatchStatus.LIVE, FINISHED_AT - timedelta(hours=1)),
        change(MatchStatus.FINISHED, FINISHED_AT),
    ]

    assert voting_closes_at(status=MatchStatus.FINISHED, changes=changes) == CLOSES_AT


def test_closes_day_after_last_finish():
    # Матч по ошибке завершили, вернули в игру и завершили снова.
    later = FINISHED_AT + timedelta(minutes=10)
    changes = [
        change(MatchStatus.FINISHED, FINISHED_AT),
        change(MatchStatus.LIVE, FINISHED_AT + timedelta(minutes=1)),
        change(MatchStatus.FINISHED, later),
    ]

    closes_at = voting_closes_at(status=MatchStatus.FINISHED, changes=changes)

    assert closes_at == later + timedelta(hours=24)


def test_no_closing_time_while_match_goes_on():
    changes = [
        change(MatchStatus.FINISHED, FINISHED_AT),
        change(MatchStatus.LIVE, FINISHED_AT + timedelta(minutes=1)),
    ]

    assert voting_closes_at(status=MatchStatus.LIVE, changes=changes) is None


def test_no_closing_time_without_finish_in_log():
    assert voting_closes_at(status=MatchStatus.FINISHED, changes=[]) is None


def test_open_until_closing_time():
    before = CLOSES_AT - timedelta(seconds=1)

    assert is_voting_open(closes_at=CLOSES_AT, now=before)
    assert not is_voting_open(closes_at=CLOSES_AT, now=CLOSES_AT)
    assert not is_voting_open(closes_at=None, now=before)


def test_results_sorted_by_votes_then_name():
    results = count_votes(voted_player_ids=[1, 9, 1, 8, 9, 1], players=PLAYERS)

    assert [(row.player, row.votes) for row in results] == [
        (zaitsev, 3),
        (orlov, 2),
        (belov, 1),
    ]


def test_tie_sorted_by_name():
    results = count_votes(voted_player_ids=[9, 8], players=PLAYERS)

    assert [row.player for row in results] == [belov, orlov]


def test_vote_for_unknown_player_ignored():
    results = count_votes(voted_player_ids=[9, 777], players=PLAYERS)

    assert [row.player for row in results] == [orlov]


def test_winner_with_most_votes():
    results = count_votes(voted_player_ids=[9, 9, 1], players=PLAYERS)

    assert pick_winner(results) == orlov


def test_no_winner_on_tie():
    results = count_votes(voted_player_ids=[9, 9, 1, 1, 8], players=PLAYERS)

    assert pick_winner(results) is None


def test_no_winner_without_votes():
    assert pick_winner([]) is None


def test_summary_after_closing_has_winner():
    summary = summarize_votes(
        voted_player_ids=[9, 9, 1],
        players=PLAYERS,
        closes_at=CLOSES_AT,
        now=CLOSES_AT + timedelta(minutes=1),
    )

    assert not summary.is_open
    assert summary.closes_at == CLOSES_AT
    assert summary.winner == orlov


def test_summary_while_open_has_no_winner():
    summary = summarize_votes(
        voted_player_ids=[9, 9, 1],
        players=PLAYERS,
        closes_at=CLOSES_AT,
        now=CLOSES_AT - timedelta(minutes=1),
    )

    assert summary.is_open
    assert summary.winner is None
    assert [row.votes for row in summary.results] == [2, 1]


def test_summary_of_unfinished_match():
    summary = summarize_votes(
        voted_player_ids=[], players=PLAYERS, closes_at=None, now=FINISHED_AT
    )

    assert not summary.is_open
    assert summary.closes_at is None
    assert summary.results == []
    assert summary.winner is None
