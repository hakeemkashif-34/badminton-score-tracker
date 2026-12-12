"""Turns the game state into a spoken sentence and says it out loud."""

import shutil
import subprocess

from badminton_tracker import config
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


# The Mac's say command reads [[slnc 500]] as half a second of silence.
PAUSE_AFTER_OUT = "[[slnc 500]]"


def build_rally_call(game, out_of_bounds):
    """The score call, with "Out of bounds." and a short pause first when the rally ended OUT."""
    call = build_score_call(game)
    if out_of_bounds:
        return f"Out of bounds. {PAUSE_AFTER_OUT} {call}"
    return call


def installed_voice_names(say_voice_listing):
    """Read voice names from the output of `say -v '?'`.

    Each line looks like: "Evan (Enhanced)     en_US    # Hello! My name is Evan."
    The name is everything before the language code.
    """
    voice_names = []
    for line in say_voice_listing.splitlines():
        name_and_language = line.split("#")[0].strip()
        if name_and_language:
            name, _language = name_and_language.rsplit(maxsplit=1)
            voice_names.append(name)
    return voice_names


def choose_voice(preferred_voice, installed_voices):
    """The preferred voice if it is installed, otherwise None (system default)."""
    if preferred_voice in installed_voices:
        return preferred_voice
    return None


def build_say_command(text, voice, rate_words_per_minute):
    command = ["say"]
    if voice is not None:
        command += ["-v", voice]
    command += ["-r", str(rate_words_per_minute), text]
    return command


class Announcer:
    """Speaks with the macOS 'say' command, or prints when 'say' is not available."""

    def __init__(self):
        self.say_is_available = shutil.which("say") is not None
        self.current_speech = None
        self.voice = None
        if self.say_is_available:
            listing = subprocess.run(["say", "-v", "?"], capture_output=True, text=True).stdout
            self.voice = choose_voice(config.PREFERRED_VOICE, installed_voice_names(listing))

    def speak(self, text):
        # Stop the previous sentence so fast key presses don't queue up.
        if self.current_speech is not None and self.current_speech.poll() is None:
            self.current_speech.terminate()

        if not self.say_is_available:
            print(text)
            return
        command = build_say_command(text, self.voice, config.SPEAKING_RATE_WORDS_PER_MINUTE)
        self.current_speech = subprocess.Popen(command)
