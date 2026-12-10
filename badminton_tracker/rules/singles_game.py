"""Rules engine for one game of singles badminton.

This module has no UI code. The scoreboard, and later the detector and
other services, all drive a game through the same few methods.
"""

from enum import Enum

POINTS_TO_WIN = 21
WINNING_LEAD = 2
MAXIMUM_POINTS = 30  # at 29-29 the next point wins


class Player(Enum):
    A = "Player A"
    B = "Player B"


class ServiceCourt(Enum):
    RIGHT = "right"
    LEFT = "left"


class GameOverError(Exception):
    """Raised when a point is recorded after the game has finished."""


class NothingToUndoError(Exception):
    """Raised when undo is pressed before any point has been played."""


def other_player(player):
    if player == Player.A:
        return Player.B
    return Player.A


class SinglesGame:
    def __init__(self, first_server):
        self.scores = {Player.A: 0, Player.B: 0}
        self.server = first_server
        # One (scores, server) snapshot is saved before every point.
        self.history = []

    def score_for(self, player):
        return self.scores[player]

    @property
    def service_court(self):
        """Even score serves from the right, odd score from the left."""
        server_score = self.scores[self.server]
        if server_score % 2 == 0:
            return ServiceCourt.RIGHT
        return ServiceCourt.LEFT

    @property
    def winner(self):
        """The player who has won the game, or None if it is still going."""
        for player in (Player.A, Player.B):
            player_score = self.scores[player]
            opponent_score = self.scores[other_player(player)]
            reached_cap = player_score == MAXIMUM_POINTS
            won_with_lead = (
                player_score >= POINTS_TO_WIN
                and player_score - opponent_score >= WINNING_LEAD
            )
            if reached_cap or won_with_lead:
                return player
        return None

    @property
    def is_game_over(self):
        return self.winner is not None

    def record_rally_won_by(self, rally_winner):
        if self.is_game_over:
            raise GameOverError("The game is over. Start a new game.")
        self.history.append((dict(self.scores), self.server))
        self.scores[rally_winner] += 1
        self.server = rally_winner

    def undo_last_point(self):
        """Put the score and the server back to how they were before the last point."""
        if not self.history:
            raise NothingToUndoError("No points have been played yet.")
        self.scores, self.server = self.history.pop()
