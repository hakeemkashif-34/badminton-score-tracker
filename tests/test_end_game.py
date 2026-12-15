"""Esc is called "End game" in the game's controls panel and in the terminal.

After the game ends, run_game waits for Enter before stopping everything.
Keys typed before that message (an early Enter) are thrown away first, so
they can't skip the match report.
"""

import os
import select

from badminton_tracker.referee.game_keys import END_GAME_CONTROL, GAME_CONTROLS, game_controls

# The manual scoreboard's controls (scoreboard_window.CONTROLS_LIST), without
# importing Tkinter.
CONTROLS_LIST = [("A", "Player A's point", "blue"), ("U", "Undo", "white"), ("Esc", "Quit", "white")]
from run_game import END_GAME_MESSAGE, flush_typed_keys, report_message, wait_for_enter


def test_esc_is_end_game_in_the_game_controls_panel():
    controls = game_controls(CONTROLS_LIST)

    assert (controls[-1][0], controls[-1][1]) == ("Esc", "End game")
    assert controls[-1] == END_GAME_CONTROL
    assert controls[-1 - len(GAME_CONTROLS):-1] == GAME_CONTROLS  # V and L just before it


def test_the_manual_scoreboard_keeps_its_own_controls():
    game_controls(CONTROLS_LIST)

    assert CONTROLS_LIST[-1][:2] == ("Esc", "Quit")


def test_terminal_calls_esc_end_game():
    assert "Esc" in END_GAME_MESSAGE
    assert "End game" in END_GAME_MESSAGE


def test_report_message_says_the_game_ended_and_where_the_report_is():
    message = report_message("http://badminton.local")

    assert message.startswith("End game:")
    assert "View Report" in message
    assert "http://badminton.local" in message
    assert "Enter" in message


def test_keys_typed_before_the_prompt_are_thrown_away_first():
    order = []

    wait_for_enter("x", read=lambda prompt: order.append("read"), flush=lambda: order.append("flush"))

    assert order == ["flush", "read"]


def test_flush_throws_away_an_early_enter():
    leader, follower = os.openpty()
    try:
        os.write(leader, b"\n")  # Enter pressed during the game
        assert select.select([follower], [], [], 1)[0]  # it's waiting to be read

        flush_typed_keys(follower)

        assert not select.select([follower], [], [], 0.2)[0]
    finally:
        os.close(leader)
        os.close(follower)


def test_flush_does_nothing_when_there_is_no_terminal():
    read, write = os.pipe()
    try:
        flush_typed_keys(read)  # not a terminal: no error
    finally:
        os.close(read)
        os.close(write)
    flush_typed_keys()  # pytest's stdin isn't a terminal either
