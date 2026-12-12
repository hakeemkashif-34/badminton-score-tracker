"""Full-screen manual scoreboard.

The whole screen is one Tkinter Canvas. After every change (a point, undo,
new game, window resize) the canvas is cleared and redrawn from the
current game state, in 3 panels from top to bottom:

    1. Score panel    a card per player, the server's card highlighted
    2. Court panel    the court from the camera's view, serving quadrant filled
    3. Message panel  who serves from which side, or who won

Keys:
    A    Player A won the point (or: Player A serves first)
    B    Player B won the point (or: Player B serves first)
    U    Undo the last point
    N    New game
    H    Show or hide the controls panel (or click the Controls button)
    Esc  Quit
"""

import tkinter as tk

from badminton_tracker.rules.court_layout import Quadrant, serving_quadrant
from badminton_tracker.rules.singles_game import (
    GameOverError,
    NothingToUndoError,
    Player,
    SinglesGame,
    other_player,
)
from badminton_tracker.scoreboard import theme
from badminton_tracker.scoreboard.announcer import Announcer, build_score_call
from badminton_tracker.scoreboard.drawing import (
    blend_colours,
    draw_shuttle,
    rounded_rectangle,
)

KEY_TO_PLAYER = {"a": Player.A, "b": Player.B}

# (key, description, colour) for each line of the controls panel.
CONTROLS_LIST = [
    ("A", "Player A's point", theme.PLAYER_COLOURS[Player.A]),
    ("B", "Player B's point", theme.PLAYER_COLOURS[Player.B]),
    ("U", "Undo", theme.TEXT),
    ("N", "New game", theme.TEXT),
    ("Esc", "Quit", theme.TEXT),
]

# Real court size in metres. Seen from the camera, the length runs left to right.
COURT_LENGTH = 13.4
COURT_WIDTH = 6.1
NET_X = COURT_LENGTH / 2
SHORT_SERVICE_LINE_DISTANCE = 1.98  # from the net
DOUBLES_LONG_SERVICE_LINE_DISTANCE = 0.76  # in from the back line
SINGLES_SIDELINE_DISTANCE = 0.46  # in from the outer sideline
CENTRE_LINE_Y = COURT_WIDTH / 2

# Each quadrant's singles service court in metres: (left, top, right, bottom).
SERVICE_COURTS = {
    Quadrant.TOP_LEFT: (0, SINGLES_SIDELINE_DISTANCE, NET_X - SHORT_SERVICE_LINE_DISTANCE, CENTRE_LINE_Y),
    Quadrant.BOTTOM_LEFT: (0, CENTRE_LINE_Y, NET_X - SHORT_SERVICE_LINE_DISTANCE, COURT_WIDTH - SINGLES_SIDELINE_DISTANCE),
    Quadrant.TOP_RIGHT: (NET_X + SHORT_SERVICE_LINE_DISTANCE, SINGLES_SIDELINE_DISTANCE, COURT_LENGTH, CENTRE_LINE_Y),
    Quadrant.BOTTOM_RIGHT: (NET_X + SHORT_SERVICE_LINE_DISTANCE, CENTRE_LINE_Y, COURT_LENGTH, COURT_WIDTH - SINGLES_SIDELINE_DISTANCE),
}
QUADRANTS_ON_PLAYER_A_SIDE = (Quadrant.TOP_LEFT, Quadrant.BOTTOM_LEFT)


class ScoreboardWindow:
    def __init__(self, root, announcer, fullscreen=True, window_width=None):
        self.root = root
        self.announcer = announcer
        self.game = None  # None means we are waiting to choose the first server
        self.controls_are_open = False
        self.waiting_message = "Press A or B to choose who serves first"

        self.root.title("Badminton Score Tracker")
        self.root.configure(background=theme.BACKGROUND)
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        if fullscreen:
            self.root.geometry(f"{screen_width}x{screen_height}+0+0")
            self.root.attributes("-fullscreen", True)
        else:
            # A normal window on the right, so the camera window fits beside it.
            width = window_width or screen_width // 2
            height = min(screen_height, round(width / 1.6))
            self.root.geometry(f"{width}x{height}+{screen_width - width}+0")

        self.canvas = tk.Canvas(self.root, background=theme.BACKGROUND, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda event: self.redraw())
        self.root.bind("<Key>", self.on_key_press)

        # Canvas items tagged "controls_button" act as one clickable button.
        self.canvas.tag_bind("controls_button", "<Button-1>", lambda event: self.toggle_controls())
        self.canvas.tag_bind("controls_button", "<Enter>", lambda event: self.canvas.config(cursor="hand2"))
        self.canvas.tag_bind("controls_button", "<Leave>", lambda event: self.canvas.config(cursor=""))

        self.redraw()

    # ----- Keys and game actions -----

    def on_key_press(self, event):
        self.handle_key(event.keysym.lower())

    def handle_key(self, key):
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
        elif key == "h":
            self.toggle_controls()

    def toggle_controls(self):
        self.controls_are_open = not self.controls_are_open
        self.redraw()

    def start_new_game(self):
        self.game = None
        self.redraw()
        self.announcer.speak("New game. Who serves first?")

    def choose_first_server(self, first_server):
        self.game = SinglesGame(first_server=first_server)
        self.redraw()
        self.announcer.speak(build_score_call(self.game))

    def record_point(self, rally_winner):
        try:
            self.game.record_rally_won_by(rally_winner)
        except GameOverError:
            return  # ignore extra presses after the game ends
        self.redraw()
        self.announcer.speak(build_score_call(self.game))

    def undo_point(self):
        if self.game is None:
            return
        try:
            self.game.undo_last_point()
        except NothingToUndoError:
            return
        self.redraw()
        self.announcer.speak(build_score_call(self.game))

    # ----- Drawing -----

    def highlighted_player(self):
        """The server during play, the winner at game over, or None before the start."""
        if self.game is None:
            return None
        if self.game.is_game_over:
            return self.game.winner
        return self.game.server

    def redraw(self):
        canvas = self.canvas
        canvas.delete("all")

        screen_width = canvas.winfo_width()
        screen_height = canvas.winfo_height()
        if screen_width < 100 or screen_height < 100:  # not shown on screen yet
            screen_width = self.root.winfo_screenwidth()
            screen_height = self.root.winfo_screenheight()

        # All sizes are a share of the screen height, so the layout scales.
        self.unit = screen_height / 100
        gap = 2 * self.unit
        panel_width = min(screen_width - 2 * gap, 1.7 * screen_height)
        panel_left = (screen_width - panel_width) / 2
        panel_right = panel_left + panel_width

        score_top = gap
        score_bottom = score_top + 25 * self.unit
        court_top = score_bottom + gap
        court_bottom = court_top + 50 * self.unit
        message_top = court_bottom + gap
        message_bottom = message_top + 10 * self.unit

        self.draw_score_panel(panel_left, score_top, panel_right, score_bottom)
        self.draw_court_panel(panel_left, court_top, panel_right, court_bottom)
        self.draw_message_panel(panel_left, message_top, panel_right, message_bottom)
        self.draw_controls_button(panel_right, message_bottom + gap)
        if self.controls_are_open:
            self.draw_controls_panel(screen_width / 2, (court_top + court_bottom) / 2)

    def draw_panel_box(self, x1, y1, x2, y2):
        rounded_rectangle(
            self.canvas, x1, y1, x2, y2, radius=2.5 * self.unit,
            fill=theme.PANEL_FILL, outline=theme.PANEL_BORDER, width=1,
        )

    def draw_score_panel(self, x1, y1, x2, y2):
        self.draw_panel_box(x1, y1, x2, y2)
        padding = 2.5 * self.unit
        card_width = (x2 - x1 - 3 * padding) / 2

        for index, player in enumerate((Player.A, Player.B)):
            card_left = x1 + padding + index * (card_width + padding)
            self.draw_score_card(card_left, y1 + padding, card_left + card_width, y2 - padding, player)

    def draw_score_card(self, x1, y1, x2, y2, player):
        canvas = self.canvas
        unit = self.unit
        player_colour = theme.PLAYER_COLOURS[player]
        is_highlighted = player == self.highlighted_player()
        radius = 2 * unit

        if is_highlighted:
            # Glow: a few wider, darker rings behind a bright border.
            for ring in (3, 2, 1):
                spread = ring * 0.35 * unit
                rounded_rectangle(
                    canvas, x1 - spread, y1 - spread, x2 + spread, y2 + spread, radius + spread,
                    fill="", outline=blend_colours(player_colour, theme.PANEL_FILL, 0.45 + ring * 0.15),
                    width=0.5 * unit,
                )
            border_colour, border_width = player_colour, 0.45 * unit
            card_fill = blend_colours(theme.PANEL_FILL, player_colour, 0.10)
        else:
            border_colour, border_width = blend_colours(player_colour, theme.PANEL_FILL, 0.55), 0.2 * unit
            card_fill = theme.PANEL_FILL

        rounded_rectangle(canvas, x1, y1, x2, y2, radius, fill=card_fill, outline=border_colour, width=border_width)

        centre_x = (x1 + x2) / 2
        canvas.create_text(
            centre_x, y1 + 3.6 * unit, text=player.value.upper(),
            font=theme.font(3.4 * unit, "bold"), fill=player_colour,
        )
        score = 0 if self.game is None else self.game.score_for(player)
        canvas.create_text(
            centre_x, (y1 + 5.5 * unit + y2) / 2 + 0.5 * unit, text=str(score),
            font=theme.font(15 * unit, "bold"), fill=theme.TEXT,
        )

        if is_highlighted:
            badge_text = "WINNER" if self.game.is_game_over else "SERVING"
            self.draw_badge(x2 - 1.6 * unit, y1 + 1.6 * unit, badge_text, player_colour)

    def draw_badge(self, right_x, top_y, text, colour):
        """A small pill-shaped label, anchored at its top-right corner."""
        unit = self.unit
        badge_font = theme.font(1.7 * unit, "bold")
        badge_height = 3.2 * unit
        text_item = self.canvas.create_text(0, 0, text=text, font=badge_font, anchor="w")
        text_left, _, text_right, _ = self.canvas.bbox(text_item)
        badge_width = (text_right - text_left) + 3 * unit
        self.canvas.delete(text_item)

        left_x = right_x - badge_width
        rounded_rectangle(
            self.canvas, left_x, top_y, right_x, top_y + badge_height, badge_height / 2,
            fill=colour, outline="",
        )
        self.canvas.create_text(
            (left_x + right_x) / 2, top_y + badge_height / 2, text=text,
            font=badge_font, fill=theme.BACKGROUND,
        )

    def draw_court_panel(self, x1, y1, x2, y2):
        self.draw_panel_box(x1, y1, x2, y2)
        canvas = self.canvas
        unit = self.unit

        # Fit the court in the panel at its real proportions, leaving room for the A and B labels.
        side_label_space = 8 * unit
        available_width = (x2 - x1) - 2 * side_label_space
        available_height = (y2 - y1) - 6 * unit
        pixels_per_metre = min(available_width / COURT_LENGTH, available_height / COURT_WIDTH)
        court_pixel_width = COURT_LENGTH * pixels_per_metre
        court_pixel_height = COURT_WIDTH * pixels_per_metre
        court_left = (x1 + x2 - court_pixel_width) / 2
        court_top = (y1 + y2 - court_pixel_height) / 2

        def to_pixels(metres_x, metres_y):
            return court_left + metres_x * pixels_per_metre, court_top + metres_y * pixels_per_metre

        # Court surface, each half tinted lightly in that player's colour.
        for player, (half_start, half_end) in ((Player.A, (0, NET_X)), (Player.B, (NET_X, COURT_LENGTH))):
            half_x1, half_y1 = to_pixels(half_start, 0)
            half_x2, half_y2 = to_pixels(half_end, COURT_WIDTH)
            tint = blend_colours(theme.COURT_SURFACE, theme.PLAYER_COLOURS[player], 0.10)
            canvas.create_rectangle(half_x1, half_y1, half_x2, half_y2, fill=tint, outline="")

        # Serving quadrant, filled in the server's colour.
        serving = None
        if self.game is not None and not self.game.is_game_over:
            serving = serving_quadrant(self.game)
            quad_x1, quad_y1 = to_pixels(*SERVICE_COURTS[serving][:2])
            quad_x2, quad_y2 = to_pixels(*SERVICE_COURTS[serving][2:])
            canvas.create_rectangle(
                quad_x1, quad_y1, quad_x2, quad_y2,
                fill=blend_colours(theme.PLAYER_COLOURS[self.game.server], theme.COURT_SURFACE, 0.15),
                outline="",
            )

        self.draw_court_lines(to_pixels, pixels_per_metre)

        # Quadrant numbers, shown subtly in the back corner of each service court,
        # just inside the doubles long service line.
        for quadrant, (left, top, right, bottom) in SERVICE_COURTS.items():
            number_x = left + 1.25 if quadrant in QUADRANTS_ON_PLAYER_A_SIDE else right - 1.25
            number_y = top + 0.5 if top < CENTRE_LINE_Y else bottom - 0.5
            pixel_x, pixel_y = to_pixels(number_x, number_y)
            number_colour = theme.BACKGROUND if quadrant == serving else blend_colours(theme.COURT_LINE, theme.COURT_SURFACE, 0.55)
            canvas.create_text(pixel_x, pixel_y, text=str(quadrant.value), font=theme.font(2.4 * unit, "bold"), fill=number_colour)

        if serving is not None:
            left, top, right, bottom = SERVICE_COURTS[serving]
            shuttle_x, shuttle_y = to_pixels((left + right) / 2, (top + bottom) / 2)
            cork_direction = 1 if serving in QUADRANTS_ON_PLAYER_A_SIDE else -1  # cork points at the net
            draw_shuttle(canvas, shuttle_x, shuttle_y, 9 * unit, cork_direction, theme.TEXT, theme.BACKGROUND)

        # A and B labels beside each half.
        court_middle_y = court_top + court_pixel_height / 2
        for player, label_x in ((Player.A, court_left - side_label_space / 2), (Player.B, court_left + court_pixel_width + side_label_space / 2)):
            canvas.create_text(label_x, court_middle_y, text=player.name, font=theme.font(6 * unit, "bold"), fill=theme.PLAYER_COLOURS[player])

    def draw_court_lines(self, to_pixels, pixels_per_metre):
        canvas = self.canvas
        line_width = max(2, 0.05 * pixels_per_metre)

        def line(start_x, start_y, end_x, end_y):
            canvas.create_line(*to_pixels(start_x, start_y), *to_pixels(end_x, end_y), fill=theme.COURT_LINE, width=line_width)

        # Outer boundary.
        canvas.create_rectangle(*to_pixels(0, 0), *to_pixels(COURT_LENGTH, COURT_WIDTH), outline=theme.COURT_LINE, width=line_width)
        # Singles sidelines.
        line(0, SINGLES_SIDELINE_DISTANCE, COURT_LENGTH, SINGLES_SIDELINE_DISTANCE)
        line(0, COURT_WIDTH - SINGLES_SIDELINE_DISTANCE, COURT_LENGTH, COURT_WIDTH - SINGLES_SIDELINE_DISTANCE)
        # Short service lines, centre lines and doubles long service lines, on each side of the net.
        for short_line_x, back_x, long_service_x in (
            (NET_X - SHORT_SERVICE_LINE_DISTANCE, 0, DOUBLES_LONG_SERVICE_LINE_DISTANCE),
            (NET_X + SHORT_SERVICE_LINE_DISTANCE, COURT_LENGTH, COURT_LENGTH - DOUBLES_LONG_SERVICE_LINE_DISTANCE),
        ):
            line(short_line_x, 0, short_line_x, COURT_WIDTH)
            line(back_x, CENTRE_LINE_Y, short_line_x, CENTRE_LINE_Y)
            line(long_service_x, 0, long_service_x, COURT_WIDTH)

        # The net, a thicker line reaching just past the sidelines.
        canvas.create_line(
            *to_pixels(NET_X, -0.35), *to_pixels(NET_X, COURT_WIDTH + 0.35),
            fill=theme.NET, width=line_width * 2.6, capstyle="round",
        )

    def draw_message_panel(self, x1, y1, x2, y2):
        self.draw_panel_box(x1, y1, x2, y2)
        centre_x, centre_y = (x1 + x2) / 2, (y1 + y2) / 2
        message_font = theme.font(4.6 * self.unit, "bold")

        if self.game is None:
            self.canvas.create_text(centre_x, centre_y, text=self.waiting_message, font=message_font, fill=theme.TEXT)
            return

        if self.game.is_game_over:
            winner = self.game.winner
            winner_score = self.game.score_for(winner)
            loser_score = self.game.score_for(other_player(winner))
            self.draw_centred_message_parts(centre_x, centre_y, [
                (f"{winner.value} wins {winner_score} to {loser_score}", message_font, theme.PLAYER_COLOURS[winner]),
                ("     Press N for a new game", theme.font(2.6 * self.unit), theme.MUTED_TEXT),
            ])
            return

        server = self.game.server
        side = self.game.service_court.value
        self.canvas.create_text(
            centre_x, centre_y, text=f"{server.value} serves from the {side} side",
            font=message_font, fill=theme.PLAYER_COLOURS[server],
        )

    def draw_controls_button(self, right_x, top_y):
        """A small rounded button in the bottom-right corner, lined up with the panels."""
        unit = self.unit
        button_width, button_height = 15 * unit, 4.2 * unit
        label = "Hide controls" if self.controls_are_open else "Controls"
        rounded_rectangle(
            self.canvas, right_x - button_width, top_y, right_x, top_y + button_height, button_height / 2,
            fill=theme.PANEL_FILL, outline=theme.MUTED_TEXT if self.controls_are_open else theme.PANEL_BORDER,
            width=1, tags="controls_button",
        )
        self.canvas.create_text(
            right_x - button_width / 2, top_y + button_height / 2, text=label,
            font=theme.font(1.9 * unit, "bold"), fill=theme.MUTED_TEXT, tags="controls_button",
        )

    def draw_controls_panel(self, centre_x, centre_y):
        """The list of keys, in a rounded box drawn on top of the court."""
        canvas = self.canvas
        unit = self.unit
        row_height = 6.2 * unit
        panel_width = 44 * unit
        panel_height = 11 * unit + row_height * len(CONTROLS_LIST)
        left = centre_x - panel_width / 2
        top = centre_y - panel_height / 2

        # A soft shadow, then the panel itself.
        rounded_rectangle(canvas, left - unit, top - unit, left + panel_width + unit, top + panel_height + unit,
                          3.5 * unit, fill=theme.BACKGROUND, outline="")
        rounded_rectangle(canvas, left, top, left + panel_width, top + panel_height, 2.5 * unit,
                          fill="#15151a", outline=theme.MUTED_TEXT, width=1)
        canvas.create_text(centre_x, top + 4.2 * unit, text="Controls",
                           font=theme.font(3 * unit, "bold"), fill=theme.TEXT)

        key_cap_width, key_cap_height = 8 * unit, 4.4 * unit
        key_cap_left = left + 5 * unit
        for row, (key_label, description, colour) in enumerate(CONTROLS_LIST):
            row_middle_y = top + 9 * unit + row_height * (row + 0.5)
            rounded_rectangle(
                canvas, key_cap_left, row_middle_y - key_cap_height / 2,
                key_cap_left + key_cap_width, row_middle_y + key_cap_height / 2, 0.9 * unit,
                fill=theme.PANEL_FILL, outline=colour, width=0.25 * unit,
            )
            canvas.create_text(key_cap_left + key_cap_width / 2, row_middle_y, text=key_label,
                               font=theme.font(2.2 * unit, "bold"), fill=colour)
            canvas.create_text(key_cap_left + key_cap_width + 3 * unit, row_middle_y, text=description,
                               font=theme.font(2.6 * unit), fill=colour, anchor="w")

    def draw_centred_message_parts(self, centre_x, centre_y, parts):
        """Draw pieces of text in different styles side by side, centred as one line."""
        items = []
        next_x = 0
        for text, part_font, colour in parts:
            item = self.canvas.create_text(next_x, centre_y, text=text, font=part_font, fill=colour, anchor="w")
            next_x = self.canvas.bbox(item)[2]
            items.append(item)
        total_width = next_x
        for item in items:
            self.canvas.move(item, centre_x - total_width / 2, 0)


def main():
    root = tk.Tk()
    ScoreboardWindow(root, Announcer())
    root.mainloop()
