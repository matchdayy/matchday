"""Схемы голосования за лучшего игрока матча (VoteResults и VoteInput в контракте)."""

from datetime import datetime
from typing import Self

from pydantic import BaseModel

from app.schemas.common import PlayerShort
from app.services.votes import VoteSummary


class VoteInput(BaseModel):
    """Тело голоса."""

    player_id: int


class VoteResult(BaseModel):
    """Строка итогов: игрок и сколько у него голосов."""

    player: PlayerShort
    team_id: int
    votes: int


class VoteResults(BaseModel):
    """Итоги голосования по матчу."""

    match_id: int
    is_open: bool
    closes_at: datetime | None
    """Через сутки после завершения матча. Пусто — матч ещё не завершён."""
    my_vote_player_id: int | None
    """За кого голосовал тот, кто спрашивает. Пусто — не голосовал или не вошёл."""
    results: list[VoteResult]
    """По убыванию голосов, игроков без голосов нет."""
    winner: PlayerShort | None
    """Только после закрытия голосования. При равенстве лидеров — пусто."""

    @classmethod
    def from_summary(
        cls, *, match_id: int, summary: VoteSummary, my_vote_player_id: int | None
    ) -> Self:
        winner = summary.winner
        return cls(
            match_id=match_id,
            is_open=summary.is_open,
            closes_at=summary.closes_at,
            my_vote_player_id=my_vote_player_id,
            results=[
                VoteResult(
                    player=PlayerShort.model_validate(row.player),
                    team_id=row.player.team_id,
                    votes=row.votes,
                )
                for row in summary.results
            ],
            winner=PlayerShort.model_validate(winner) if winner else None,
        )
