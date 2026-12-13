"""Where each scoreboard panel goes, and how big its text is, for any window.

Pure arithmetic, no Tk, so it can be tested. Sizes are in screen pixels.

A wide window (full screen) keeps the original look: the 2 score cards
side by side. A tall, narrow window (beside the camera window) stacks
the cards, and gives the court only the height it needs, so everything
grows to fill the window.

In a game, a small LIVE or REPLAY label sits above the 2 score cards,
which move down a little to make room. The manual scoreboard has none.
"""

from typing import NamedTuple

from badminton_tracker.rules.singles_game import Player

# The court drawn on the scoreboard, in metres. The length runs left to right.
COURT_LENGTH = 13.4
COURT_WIDTH = 6.1

# The short service lines are drawn 1/3 as far from the net as on a real
# court (1.98 m), so the 4 service boxes stand out. Drawing only: IN/OUT
# calls use the real court in court/geometry.py.
DRAWN_SHORT_SERVICE_LINE_FROM_NET = 1.98 / 3

# Share of the free height for each panel, top to bottom.
SCORE_SHARE, COURT_SHARE, MESSAGE_SHARE = 24, 53, 8
# Room around the court drawing, in units: beside it for the A and B labels, and above and below.
COURT_SIDE_UNITS = 5
COURT_MARGIN_UNITS = 4

LIVE_LABEL = "LIVE"
REPLAY_LABEL = "REPLAY"
# The label's text size, as a share of the player name's.
LABEL_FONT_SHARE = 0.45


class Rect(NamedTuple):
    x1: float
    y1: float
    x2: float
    y2: float

    @property
    def width(self):
        return self.x2 - self.x1

    @property
    def height(self):
        return self.y2 - self.y1

    @property
    def centre(self):
        return ((self.x1 + self.x2) / 2, (self.y1 + self.y2) / 2)


class CourtDrawing(NamedTuple):
    left: float
    top: float
    pixels_per_metre: float
    side_label_space: float  # room for the A and B labels beside the court


class Layout(NamedTuple):
    unit: float
    gap: float
    score: Rect
    cards: dict  # Player -> Rect
    cards_stacked: bool
    name_font: float
    digit_font: float
    badge_font: float
    court: Rect
    court_drawing: CourtDrawing
    message: Rect
    message_font: float
    button: Rect
    button_font: float
    label: object  # Rect above the score cards for LIVE or REPLAY, or None for no label
    label_font: float


def _court_drawing(court, unit):
    side = COURT_SIDE_UNITS * unit
    ppm = min((court.width - 2 * side) / COURT_LENGTH, (court.height - COURT_MARGIN_UNITS * unit) / COURT_WIDTH)
    left = court.x1 + (court.width - COURT_LENGTH * ppm) / 2
    top = court.y1 + (court.height - COURT_WIDTH * ppm) / 2
    return CourtDrawing(left, top, ppm, side)


def game_label(replay):
    """The label above the scores: REPLAY for a replayed video, LIVE for a live game."""
    return REPLAY_LABEL if replay else LIVE_LABEL


def _score_cards(inner, pad, stacked):
    """The 2 score cards inside the score panel's padded area."""
    if stacked:
        card_height = (inner.height - pad) / 2
        return {
            Player.A: Rect(inner.x1, inner.y1, inner.x2, inner.y1 + card_height),
            Player.B: Rect(inner.x1, inner.y2 - card_height, inner.x2, inner.y2),
        }
    card_width = (inner.width - pad) / 2
    return {
        Player.A: Rect(inner.x1, inner.y1, inner.x1 + card_width, inner.y2),
        Player.B: Rect(inner.x2 - card_width, inner.y1, inner.x2, inner.y2),
    }


def _name_font(card):
    return min(0.17 * card.height, 0.11 * card.width)


def scoreboard_layout(width, height, labelled=False):
    unit = min(width, height) / 100
    gap = 2 * unit
    panel_width = min(width - 2 * gap, 1.7 * height)
    left = (width - panel_width) / 2
    right = left + panel_width
    button_height = 4.2 * unit

    # 5 gaps: above the score, between the 4 rows, and below the button.
    free = height - 5 * gap - button_height
    total_share = SCORE_SHARE + COURT_SHARE + MESSAGE_SHARE
    message_height = free * MESSAGE_SHARE / total_share
    court_height = free * COURT_SHARE / total_share
    # The court is wider than tall. In a narrow window, give it only the
    # height it needs and pass the rest to the score cards.
    side = COURT_SIDE_UNITS * unit
    court_needed = (panel_width - 2 * side) / COURT_LENGTH * COURT_WIDTH + COURT_MARGIN_UNITS * unit
    court_height = min(court_height, court_needed)
    score_height = free - court_height - message_height

    score = Rect(left, gap, right, gap + score_height)
    court = Rect(left, score.y2 + gap, right, score.y2 + gap + court_height)
    message = Rect(left, court.y2 + gap, right, court.y2 + gap + message_height)
    button_width = 18 * unit
    button = Rect(right - button_width, message.y2 + gap, right, message.y2 + gap + button_height)

    # Score cards.
    pad = 2.5 * unit
    inner = Rect(score.x1 + pad, score.y1 + pad, score.x2 - pad, score.y2 - pad)
    stacked = score.height > 0.6 * panel_width
    cards = _score_cards(inner, pad, stacked)
    label, label_font = None, 0.0
    if labelled:
        # Sized from the unlabelled name text, then the cards start below it.
        label_font = LABEL_FONT_SHARE * _name_font(cards[Player.A])
        label_top = score.y1 + 0.6 * unit
        label = Rect(inner.x1, label_top, inner.x2, label_top + 1.6 * label_font)
        inner = Rect(inner.x1, label.y2 + 0.4 * unit, inner.x2, inner.y2)
        cards = _score_cards(inner, pad, stacked)
    card = cards[Player.A]
    name_font = _name_font(card)
    digit_font = min(0.75 * card.height, 0.69 * card.width)

    return Layout(
        unit=unit,
        gap=gap,
        score=score,
        cards=cards,
        cards_stacked=stacked,
        name_font=name_font,
        digit_font=digit_font,
        badge_font=0.5 * name_font,
        court=court,
        court_drawing=_court_drawing(court, unit),
        message=message,
        message_font=min(0.45 * message.height, (message.width - 4 * unit) / 19),
        button=button,
        button_font=2.4 * unit,
        label=label,
        label_font=label_font,
    )
