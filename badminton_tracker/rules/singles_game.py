"""Rules engine for one game of singles badminton.

This module has no UI code. The scoreboard, and later the detector and
other services, all drive a game through the same few methods.
"""

from enum import Enum


class Player(Enum):
    A = "Player A"
    B = "Player B"


class SinglesGame:
    def __init__(self, first_server):
        self.scores = {Player.A: 0, Player.B: 0}

    def score_for(self, player):
        return self.scores[player]

    def record_rally_won_by(self, rally_winner):
        self.scores[rally_winner] += 1
