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
from badminton_tracker.referee.coin_toss import toss_message_to_show
from badminton_tracker.scoreboard import theme
from badminton_tracker.scoreboard.announcer import Announcer, build_rally_call, build_score_call
from badminton_tracker.scoreboard.drawing import (
    blend_colours,
    draw_shuttle,
    rounded_rectangle,
)
from badminton_tracker.phone_link.links import qr_matrix, window_text
from badminton_tracker.scoreboard.layout import (
    COURT_LENGTH,
    COURT_WIDTH,
    DRAWN_SHORT_SERVICE_LINE_FROM_NET,
    scoreboard_layout,
)
from badminton_tracker.scoreboard.qr_view import QR, SCORE, qr_button_rect, qr_view_layout

KEY_TO_PLAYER = {"a": Player.A, "b": Player.B}

# (key, description, colour) for each line of the controls panel.
CONTROLS_LIST = [
    ("A", "Player A's point", theme.PLAYER_COLOURS[Player.A]),
    ("B", "Player B's point", theme.PLAYER_COLOURS[Player.B]),
    ("U", "Undo", theme.TEXT),
    ("N", "New game", theme.TEXT),
    ("Esc", "Quit", theme.TEXT),
]

# Real court size in metres (from layout.py). Seen from the camera, the length runs left to right.
NET_X = COURT_LENGTH / 2
SHORT_SERVICE_LINE_DISTANCE = DRAWN_SHORT_SERVICE_LINE_FROM_NET  # from the net, drawing only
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
    def __init__(self, root, announcer, fullscreen=True, place=None):
        self.root = root
        self.announcer = announcer
        self.game = None  # None means we are waiting to choose the first server
        self.controls_are_open = False
        # Shown before the game starts, as (text, colour) parts on one line.
        self.waiting_message = [("Press A or B to choose who serves first", theme.TEXT)]
        self.out_of_bounds = False  # the last rally ended OUT
        self.toss_message = None  # shown until the first rally ends
        self.controls = list(CONTROLS_LIST)  # lines of the H controls panel
        self.label = None  # small text above the scores, LIVE or REPLAY in a game
        # In a game: the QR view's link, and which view is shown (see qr_view.py).
        # Without a link there is only the score view, as before.
        self.qr_link = ""
        self.view = SCORE
        self.on_view_button = None  # called by the QR and Score buttons

        self.root.title("Badminton Score Tracker")
        self.root.configure(background=theme.BACKGROUND)
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        if fullscreen:
            self.root.geometry(f"{screen_width}x{screen_height}+0+0")
            self.root.attributes("-fullscreen", True)
        elif place is not None:
            # A normal window at (x, y, width, height), beside the camera window.
            x, y, width, height = place
            self.root.geometry(f"{width}x{height}+{x}+{y}")

        self.canvas = tk.Canvas(self.root, background=theme.BACKGROUND, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda event: self.redraw())
        self.root.bind("<Key>", self.on_key_press)

        # Canvas items tagged "controls_button" act as one clickable button.
        self.canvas.tag_bind("controls_button", "<Button-1>", lambda event: self.toggle_controls())
        self.canvas.tag_bind("controls_button", "<Enter>", lambda event: self.canvas.config(cursor="hand2"))
        self.canvas.tag_bind("controls_button", "<Leave>", lambda event: self.canvas.config(cursor=""))
        self.canvas.tag_bind("view_button", "<Button-1>", lambda event: self.view_button_pressed())
        self.canvas.tag_bind("view_button", "<Enter>", lambda event: self.canvas.config(cursor="hand2"))
        self.canvas.tag_bind("view_button", "<Leave>", lambda event: self.canvas.config(cursor=""))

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

    def view_button_pressed(self):
        if self.on_view_button is not None:
            self.on_view_button()

    def toggle_controls(self):
        self.controls_are_open = not self.controls_are_open
        self.redraw()

    def start_new_game(self):
        self.game = None
        self.out_of_bounds = False
        self.redraw()
        self.announcer.speak("New game. Who serves first?")

    def choose_first_server(self, first_server):
        self.game = SinglesGame(first_server=first_server)
        self.redraw()
        self.announcer.speak(build_score_call(self.game))

    def record_point(self, rally_winner, out_of_bounds=False):
        try:
            self.game.record_rally_won_by(rally_winner)
        except GameOverError:
            return  # ignore extra presses after the game ends
        self.out_of_bounds = out_of_bounds
        self.redraw()
        self.announcer.speak(build_rally_call(self.game, out_of_bounds))

    def undo_point(self):
        if self.game is None:
            return
        try:
            self.game.undo_last_point()
        except NothingToUndoError:
            return
        self.out_of_bounds = False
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

        width = canvas.winfo_width()
        height = canvas.winfo_height()
        if width < 100 or height < 100:  # not shown on screen yet
            width = self.root.winfo_screenwidth()
            height = self.root.winfo_screenheight()

        # Every size comes from the window size, so the layout fills any window.
        layout = scoreboard_layout(width, height, labelled=self.label is not None)
        self.unit = layout.unit
        if self.qr_link and self.view == QR:
            self.draw_qr_view(width, height)
            return
        self.draw_score_panel(layout)
        self.draw_court_panel(layout)
        self.draw_message_panel(layout)
        self.draw_controls_button(layout)
        if self.qr_link:
            self.draw_view_button(qr_button_rect(layout), "QR", layout.button_font)
        if self.controls_are_open:
            self.draw_controls_panel(width / 2, layout.court.centre[1])

    # ----- QR view -----

    def draw_qr_view(self, width, height):
        """2 lines and a big QR code that opens the phone scoreboard, and a Score button."""
        canvas = self.canvas
        headline, scan = window_text()
        matrix = qr_matrix(self.qr_link)
        view = qr_view_layout(width, height, len(matrix))
        canvas.create_text(width / 2, view.headline_y, text=headline,
                           font=theme.font(view.headline_font, "bold"), fill=theme.TEXT)
        canvas.create_text(width / 2, view.scan_y, text=scan, font=theme.font(view.scan_font), fill=theme.MUTED_TEXT)
        size = view.square * len(matrix)
        canvas.create_rectangle(view.qr_x, view.qr_y, view.qr_x + size, view.qr_y + size, fill="#ffffff", width=0)
        for row, values in enumerate(matrix):
            for column, value in enumerate(values):
                if value:
                    x = view.qr_x + column * view.square
                    y = view.qr_y + row * view.square
                    canvas.create_rectangle(x, y, x + view.square, y + view.square, fill="#000000", width=0)
        self.draw_view_button(view.button, "Score", 0.45 * view.button.height, bright=True)

    def draw_view_button(self, rect, label, font_size, bright=False):
        """The QR or Score button: a rounded button that switches the view.
        bright: white with dark text, so it stands out on the black QR view."""
        x1, y1, x2, y2 = (round(v) for v in rect)
        fill, text = ("#ffffff", "#000000") if bright else (theme.PANEL_FILL, theme.TEXT)
        rounded_rectangle(self.canvas, x1, y1, x2, y2, (y2 - y1) / 4, fill=fill,
                          outline=theme.PANEL_BORDER, width=max(1, round(0.3 * self.unit)), tags="view_button")
        self.canvas.create_text(*rect.centre, text=label, font=theme.font(font_size, "bold"),
                                fill=text, tags="view_button")

    def draw_panel_box(self, rect):
        rounded_rectangle(
            self.canvas, *rect, radius=2.5 * self.unit,
            fill=theme.PANEL_FILL, outline=theme.PANEL_BORDER, width=1,
        )

    def draw_score_panel(self, layout):
        self.draw_panel_box(layout.score)
        if layout.label is not None:
            self.canvas.create_text(
                *layout.label.centre, text=self.label,
                font=theme.font(layout.label_font, "bold"), fill=theme.MUTED_TEXT,
            )
        for player, card in layout.cards.items():
            self.draw_score_card(card, player, layout)

    def draw_score_card(self, card, player, layout):
        canvas = self.canvas
        unit = self.unit
        x1, y1, x2, y2 = card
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

        badge_left = None
        if is_highlighted:
            badge_text = "WINNER" if self.game.is_game_over else "SERVING"
            badge_left = self.draw_badge(x2 - 0.95 * layout.badge_font, y1 + 0.95 * layout.badge_font,
                                         badge_text, player_colour, layout.badge_font)

        # Player name centred at the top, or at the left if it would run into the badge.
        name_y = y1 + 1.06 * layout.name_font
        name = canvas.create_text(
            card.centre[0], name_y, text=player.value.upper(),
            font=theme.font(layout.name_font, "bold"), fill=player_colour,
        )
        if badge_left is not None and canvas.bbox(name)[2] > badge_left - unit:
            canvas.itemconfigure(name, anchor="w")
            canvas.coords(name, x1 + 0.95 * layout.badge_font, name_y)

        score = 0 if self.game is None else self.game.score_for(player)
        canvas.create_text(
            card.centre[0], (y1 + 1.6 * layout.name_font + y2) / 2 + 0.5 * unit, text=str(score),
            font=theme.font(layout.digit_font, "bold"), fill=theme.TEXT,
        )

    def draw_badge(self, right_x, top_y, text, colour, font_size):
        """A small pill-shaped label, anchored at its top-right corner. Returns its left edge."""
        badge_font = theme.font(font_size, "bold")
        badge_height = 1.9 * font_size
        text_item = self.canvas.create_text(0, 0, text=text, font=badge_font, anchor="w")
        text_left, _, text_right, _ = self.canvas.bbox(text_item)
        badge_width = (text_right - text_left) + 1.75 * font_size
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
        return left_x

    def draw_court_panel(self, layout):
        self.draw_panel_box(layout.court)
        canvas = self.canvas
        drawing = layout.court_drawing
        pixels_per_metre = drawing.pixels_per_metre
        court_left, court_top = drawing.left, drawing.top
        court_pixel_width = COURT_LENGTH * pixels_per_metre
        court_pixel_height = COURT_WIDTH * pixels_per_metre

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

        if serving is not None:
            left, top, right, bottom = SERVICE_COURTS[serving]
            shuttle_x, shuttle_y = to_pixels((left + right) / 2, (top + bottom) / 2)
            cork_direction = 1 if serving in QUADRANTS_ON_PLAYER_A_SIDE else -1  # cork points at the net
            draw_shuttle(canvas, shuttle_x, shuttle_y, 1.23 * pixels_per_metre, cork_direction, theme.TEXT, theme.BACKGROUND)

        # A and B labels beside each half.
        side = drawing.side_label_space
        label_font = theme.font(min(0.82 * pixels_per_metre, 0.75 * side), "bold")
        court_middle_y = court_top + court_pixel_height / 2
        for player, label_x in ((Player.A, court_left - side / 2), (Player.B, court_left + court_pixel_width + side / 2)):
            canvas.create_text(label_x, court_middle_y, text=player.name, font=label_font, fill=theme.PLAYER_COLOURS[player])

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

    def draw_message_panel(self, layout):
        self.draw_panel_box(layout.message)
        centre_x, centre_y = layout.message.centre
        max_width = layout.message.width - 4 * self.unit
        size = layout.message_font

        if self.game is None:
            self.draw_fitted_parts(centre_x, centre_y, max_width, [
                (text, size, "bold", colour) for text, colour in self.waiting_message
            ])
            return

        if self.game.is_game_over:
            winner = self.game.winner
            winner_score = self.game.score_for(winner)
            loser_score = self.game.score_for(other_player(winner))
            self.draw_fitted_parts(centre_x, centre_y, max_width, [
                (f"{winner.value} wins {winner_score} to {loser_score}", size, "bold", theme.PLAYER_COLOURS[winner]),
                ("     Press N for a new game", 0.57 * size, "normal", theme.MUTED_TEXT),
            ])
            return

        server = self.game.server
        text = toss_message_to_show(self.game, self.toss_message)
        if text is None:
            text = f"{server.value} serves from the {self.game.service_court.value} side"
        line = (text, size, "bold", theme.PLAYER_COLOURS[server])
        if not self.out_of_bounds:
            self.draw_fitted_parts(centre_x, centre_y, max_width, [line])
            return
        # Two lines: "Out of bounds" above the serving line.
        line_height = layout.message.height / 2
        small = min(size, 0.62 * line_height)
        self.draw_fitted_parts(centre_x, layout.message.y1 + 0.55 * line_height, max_width,
                               [("Out of bounds", small, "bold", theme.TEXT)])
        self.draw_fitted_parts(centre_x, layout.message.y2 - 0.55 * line_height, max_width,
                               [(text, small, "bold", theme.PLAYER_COLOURS[server])])

    def draw_fitted_parts(self, centre_x, centre_y, max_width, parts):
        """Draw text parts side by side as one centred line, shrunk to fit max_width."""
        def draw(shrink):
            return self.draw_centred_message_parts(centre_x, centre_y, [
                (text, theme.font(size * shrink, weight), colour) for text, size, weight, colour in parts
            ])

        items, total_width = draw(1.0)
        if total_width > max_width:
            for item in items:
                self.canvas.delete(item)
            draw(max_width / total_width)

    def draw_controls_button(self, layout):
        """A dark rounded button in the bottom-right corner. Its border is
        blue on the left half and orange on the right half."""
        canvas = self.canvas
        x1, y1, x2, y2 = (round(v) for v in layout.button)
        middle = round((x1 + x2) / 2)
        corner = round(min((x2 - x1) / 2, (y2 - y1) / 2))
        border_width = 0.45 * self.unit  # the same as a highlighted score card's border
        label = "Hide controls" if self.controls_are_open else "Controls"

        rounded_rectangle(canvas, x1, y1, x2, y2, corner / 2,
                          fill=theme.PANEL_FILL, outline="", tags="controls_button")
        # Each half of the border is one smoothed line, curved at the end like rounded_rectangle.
        for colour, end_x, inner_x in (
            (theme.PLAYER_COLOURS[Player.A], x1, x1 + corner),
            (theme.PLAYER_COLOURS[Player.B], x2, x2 - corner),
        ):
            canvas.create_line(
                middle, y1, inner_x, y1, end_x, y1, end_x, y1 + corner,
                end_x, y2 - corner, end_x, y2, inner_x, y2, middle, y2,
                smooth=True, fill=colour, width=border_width, joinstyle="round", tags="controls_button",
            )
        canvas.create_text(
            *layout.button.centre, text=label,
            font=theme.font(layout.button_font, "bold"), fill=theme.TEXT, tags="controls_button",
        )

    def draw_controls_panel(self, centre_x, centre_y):
        """The list of keys, in a rounded box drawn on top of the court."""
        canvas = self.canvas
        unit = self.unit
        row_height = 6.2 * unit
        panel_width = 56 * unit
        panel_height = 11 * unit + row_height * len(self.controls)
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
        for row, (key_label, description, colour) in enumerate(self.controls):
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
        return items, total_width


def main():
    root = tk.Tk()
    ScoreboardWindow(root, Announcer())
    root.mainloop()
