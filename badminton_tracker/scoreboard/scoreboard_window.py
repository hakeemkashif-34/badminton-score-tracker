"""Full-screen manual scoreboard.

Keys:
    A    Player A won the point (or: Player A serves first)
    B    Player B won the point (or: Player B serves first)
    U    Undo the last point
    N    New game
    Esc  Quit
"""

import tkinter as tk

from badminton_tracker.rules.singles_game import (
    GameOverError,
    NothingToUndoError,
    Player,
    SinglesGame,
    other_player,
)
from badminton_tracker.scoreboard.announcer import Announcer, build_score_call

BACKGROUND_COLOUR = "black"
TEXT_COLOUR = "white"
SERVER_COLOUR = "#f5c518"
HINT_COLOUR = "#888888"
FONT_FAMILY = "Helvetica"

KEY_TO_PLAYER = {"a": Player.A, "b": Player.B}


class ScoreboardWindow:
    def __init__(self, root, announcer):
        self.root = root
        self.announcer = announcer
        self.game = None  # None means we are waiting to choose the first server

        self.root.title("Badminton Score Tracker")
        self.root.configure(background=BACKGROUND_COLOUR)
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        self.root.geometry(f"{screen_width}x{screen_height}+0+0")
        self.root.attributes("-fullscreen", True)
        self.root.bind("<Key>", self.on_key_press)

        self.build_layout()
        self.refresh_display()

    def build_layout(self):
        screen_height = self.root.winfo_screenheight()
        score_font = (FONT_FAMILY, int(screen_height * 0.38), "bold")
        name_font = (FONT_FAMILY, int(screen_height * 0.06), "bold")
        status_font = (FONT_FAMILY, int(screen_height * 0.06))
        hint_font = (FONT_FAMILY, int(screen_height * 0.025))

        # Pack the bottom lines first so the large scores can never push them off screen.
        self.hint_label = tk.Label(
            self.root, font=hint_font,
            text="A = Player A point    B = Player B point    U = undo    N = new game    Esc = quit",
            background=BACKGROUND_COLOUR, foreground=HINT_COLOUR,
        )
        self.hint_label.pack(side="bottom", pady=(0, 30))

        self.status_label = tk.Label(
            self.root, font=status_font,
            background=BACKGROUND_COLOUR, foreground=SERVER_COLOUR,
        )
        self.status_label.pack(side="bottom", pady=(0, 20))

        scores_frame = tk.Frame(self.root, background=BACKGROUND_COLOUR)
        scores_frame.pack(expand=True, fill="both")
        # uniform keeps both columns the same width, so "21" and "1" don't shift the layout.
        scores_frame.columnconfigure(0, weight=1, uniform="score_column")
        scores_frame.columnconfigure(1, weight=1, uniform="score_column")

        self.name_labels = {}
        self.score_labels = {}
        for column, player in enumerate((Player.A, Player.B)):
            self.name_labels[player] = tk.Label(
                scores_frame, text=player.value.upper(), font=name_font,
                background=BACKGROUND_COLOUR, foreground=TEXT_COLOUR,
            )
            self.name_labels[player].grid(row=0, column=column, pady=(40, 0))
            self.score_labels[player] = tk.Label(
                scores_frame, text="0", font=score_font,
                background=BACKGROUND_COLOUR, foreground=TEXT_COLOUR,
            )
            self.score_labels[player].grid(row=1, column=column)

    def on_key_press(self, event):
        key = event.keysym.lower()
        if key == "escape":
            self.root.destroy()
        elif key == "n":
            self.start_new_game()
        elif key in KEY_TO_PLAYER and self.game is None:
            self.choose_first_server(KEY_TO_PLAYER[key])
        elif key in KEY_TO_PLAYER:
            self.record_point(KEY_TO_PLAYER[key])
        elif key == "u":
            self.undo_point()

    def start_new_game(self):
        self.game = None
        self.refresh_display()
        self.announcer.speak("New game. Who serves first?")

    def choose_first_server(self, first_server):
        self.game = SinglesGame(first_server=first_server)
        self.refresh_display()
        self.announcer.speak(build_score_call(self.game))

    def record_point(self, rally_winner):
        try:
            self.game.record_rally_won_by(rally_winner)
        except GameOverError:
            return  # ignore extra presses after the game ends
        self.refresh_display()
        self.announcer.speak(build_score_call(self.game))

    def undo_point(self):
        if self.game is None:
            return
        try:
            self.game.undo_last_point()
        except NothingToUndoError:
            return
        self.refresh_display()
        self.announcer.speak(build_score_call(self.game))

    def refresh_display(self):
        if self.game is None:
            for player in (Player.A, Player.B):
                self.score_labels[player].config(text="0", foreground=TEXT_COLOUR)
                self.name_labels[player].config(foreground=TEXT_COLOUR)
            self.status_label.config(text="Press A or B to choose who serves first")
            return

        for player in (Player.A, Player.B):
            colour = TEXT_COLOUR
            if self.game.is_game_over and player == self.game.winner:
                colour = SERVER_COLOUR
            elif not self.game.is_game_over and player == self.game.server:
                colour = SERVER_COLOUR
            self.score_labels[player].config(text=str(self.game.score_for(player)), foreground=colour)
            self.name_labels[player].config(foreground=colour)

        if self.game.is_game_over:
            winner = self.game.winner
            loser_score = self.game.score_for(other_player(winner))
            status = f"{winner.value} wins {self.game.score_for(winner)} to {loser_score}    (N = new game)"
        else:
            court = self.game.service_court.value.upper()
            status = f"{self.game.server.value} serves from the {court} side"
        self.status_label.config(text=status)


def main():
    root = tk.Tk()
    ScoreboardWindow(root, Announcer())
    root.mainloop()
