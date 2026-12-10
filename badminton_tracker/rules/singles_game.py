"""Rules engine for one game of singles badminton.

This module has no UI code. The scoreboard, and later the detector and
other services, all drive a game through the same few methods.
"""

from enum import Enum


class Player(Enum):
    A = "Player A"
    B = "Player B"


class ServiceCourt(Enum):
    RIGHT = "right"
    LEFT = "left"


class SinglesGame:
    def __init__(self, first_server):
        self.scores = {Player.A: 0, Player.B: 0}
        self.server = first_server

    def score_for(self, player):
        return self.scores[player]

    @property
    def service_court(self):
        """Even score serves from the right, odd score from the left."""
        server_score = self.scores[self.server]
        if server_score % 2 == 0:
            return ServiceCourt.RIGHT
        return ServiceCourt.LEFT

    def record_rally_won_by(self, rally_winner):
        self.scores[rally_winner] += 1
        self.server = rally_winner
