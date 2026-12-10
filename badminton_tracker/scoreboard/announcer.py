"""Turns the game state into a spoken sentence and says it out loud."""

import shutil
import subprocess

from badminton_tracker.rules.singles_game import other_player


def spoken_number(points):
    if points == 0:
        return "love"
    return str(points)


def spoken_score(first_score, second_score):
    """Say a score the way an umpire does: 'Love all', '5 all', '1, love', '11 to 10'."""
    if first_score == second_score:
        return f"{spoken_number(first_score).capitalize()} all"
    if first_score == 0 or second_score == 0:
        return f"{spoken_number(first_score).capitalize()}, {spoken_number(second_score)}"
    return f"{first_score} to {second_score}"


def build_score_call(game):
    """The sentence to say after a point, with the server's score first."""
    if game.is_game_over:
        winner = game.winner
        loser = other_player(winner)
        score = spoken_score(game.score_for(winner), game.score_for(loser))
        return f"Game. {winner.value} wins, {score}."

    server = game.server
    receiver = other_player(server)
    score = spoken_score(game.score_for(server), game.score_for(receiver))
    return f"{score}. {server.value} serves from the {game.service_court.value} side."


class Announcer:
    """Speaks with the macOS 'say' command, or prints when 'say' is not available."""

    def __init__(self):
        self.say_command = shutil.which("say")
        self.current_speech = None

    def speak(self, text):
        # Stop the previous sentence so fast key presses don't queue up.
        if self.current_speech is not None and self.current_speech.poll() is None:
            self.current_speech.terminate()

        if self.say_command is None:
            print(text)
            return
        self.current_speech = subprocess.Popen([self.say_command, text])
