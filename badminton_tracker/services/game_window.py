"""The game service's window: the Tkinter scoreboard, the voice and the keys.

Keys:
    F    Flip the coin for the first server (live games; a replay starts by itself)
    A    Player A's point
    B    Player B's point
    U    Undo the last point
    N    New game (back to the coin toss)
    V    Full-screen scoreboard, with the camera window hidden, and back
    L    Show or hide the court lines on the camera window
    H    Show or hide the controls panel
    Esc  End game: save the match and show the report on the phones

Keys typed here are sent to the detector too, and the other way round.
Tkinter polls Redis for landings and keys every few milliseconds, on
the main thread, so no threads are needed.
"""

import random

import redis

from badminton_tracker.referee.game_keys import SHARED_KEYS, game_controls
from badminton_tracker.referee.screen_split import WindowPlace, screen_area, split_places
from badminton_tracker.referee.window_placer import PLACE_TIMES_MS, mac_bring_to_front, mac_place, placement_line
from badminton_tracker.scoreboard import theme
from badminton_tracker.scoreboard.announcer import Announcer
from badminton_tracker.scoreboard.layout import game_label
from badminton_tracker.scoreboard.qr_view import ViewSwitch
from badminton_tracker.scoreboard.scoreboard_window import ScoreboardWindow
from badminton_tracker.services.bus import NO_REDIS_MESSAGE
from badminton_tracker.services.events import CAMERA_SHOWN, KEYS, key_event
from badminton_tracker.services.game_service import GameService

SENDER = "game"
POLL_MS = 10
# Wait for macOS to finish leaving full screen before placing the window.
LEAVE_FULL_SCREEN_MS = 700


class ScoreboardView:
    """Shows the game on the Tkinter scoreboard and says it out loud."""

    def __init__(self, scoreboard):
        self.scoreboard = scoreboard

    def show(self, game, out_of_bounds, toss_message):
        self.scoreboard.game = game
        self.scoreboard.out_of_bounds = out_of_bounds
        self.scoreboard.toss_message = toss_message
        self.scoreboard.redraw()

    def speak(self, text):
        self.scoreboard.announcer.speak(text)


class GameWindow:
    def __init__(self, root, bus, replay=False, metrics=None, saver=None, qr_link=""):
        """bus is a RedisBus subscribed to the key channel. A replay has no coin toss.
        qr_link: the window opens on a QR code of it, until the game starts."""
        self.root = root
        self.bus = bus
        self.running = True
        self.stop_requested = False  # set by Ctrl+C, checked each poll
        self.full_screen = False

        self.scoreboard = ScoreboardWindow(root, Announcer(), fullscreen=False, place=self.split_place())
        self.scoreboard.waiting_message = [
            ("Press ", theme.TEXT), ("F", theme.KEY_HIGHLIGHT), (" to flip a coin", theme.TEXT),
        ]
        # V and L only exist in a game, so add them to the H controls panel. Esc is End game.
        self.scoreboard.controls = game_controls(self.scoreboard.controls)
        self.scoreboard.label = game_label(replay)  # LIVE or REPLAY above the scores
        # Replace the scoreboard's own key handler.
        root.bind("<Key>", lambda event: self.handle_key(event.keysym.lower()))
        root.protocol("WM_DELETE_WINDOW", self.quit)

        self.service = GameService(bus, ScoreboardView(self.scoreboard), random.Random(), replay,
                                   metrics=metrics, saver=saver)

        # The QR view first, unless a game was already going (the service was started again).
        self.views = ViewSwitch(replay, toss_done=self.service.game is not None, rallies=self.rallies())
        self.scoreboard.qr_link = qr_link
        self.scoreboard.view = self.views.view
        self.scoreboard.on_view_button = self.toggle_view
        self.scoreboard.redraw()

    def rallies(self):
        """Calls so far in this match."""
        match = self.service.match
        return len(match["rallies"]) if match else 0

    def show_view(self):
        if self.scoreboard.view != self.views.view:
            self.scoreboard.view = self.views.view
            self.scoreboard.redraw()

    def toggle_view(self):
        """The QR or Score button."""
        self.views.toggle()
        self.show_view()

    def split_place(self):
        """The right third of the screen, between the menu bar and the Dock."""
        return split_places(screen_area(self.root))[1]

    def run(self):
        self.service.start()
        self.root.after(POLL_MS, self.poll)
        # Placed a few times while macOS settles, brought to the front the first time.
        last = len(PLACE_TIMES_MS) - 1
        for number, wait_ms in enumerate(PLACE_TIMES_MS):
            self.root.after(wait_ms, lambda first=number == 0, report=number == last: self.place_window(first, report))
        self.root.mainloop()

    def place_window(self, first=False, report=False):
        """The right third of the screen, full height. report: print where it is."""
        if self.full_screen or not self.running:
            return
        area = screen_area(self.root)
        place = split_places(area)[1]
        self.root.geometry(f"{place.width}x{place.height}+{place.x}+{place.y}")
        if first:
            self.root.deiconify()
            self.root.lift()
            self.root.focus_force()
        got = mac_place(self.root.title(), place, area, activate=first)
        how = "macOS"
        if got is None:  # not a Mac: Tk placed it
            self.root.update_idletasks()
            got = WindowPlace(self.root.winfo_x(), self.root.winfo_y(),
                              self.root.winfo_width(), self.root.winfo_height())
            how = "Tk"
        if report:
            print(placement_line("Scoreboard window", place, got, area, how))

    def quit(self):
        """Esc or closing the window: the match is saved and the phones show
        the report, then the detector stops too."""
        if self.running:
            self.running = False
            try:
                self.service.end_match()
                self.bus.publish(KEYS, key_event("escape", SENDER))
            except redis.ConnectionError:
                pass  # Redis is already gone
            self.root.destroy()

    def handle_key(self, key, from_other=False):
        if key == CAMERA_SHOWN:
            self.keep_in_front()
            return
        if key in SHARED_KEYS and not from_other:
            self.bus.publish(KEYS, key_event(key, SENDER))
        self.views.on_key(key)  # F: the coin toss shows the score
        self.show_view()
        if key == "escape":
            self.quit()
        elif key == "v":
            self.toggle_full_screen()
        elif key == "h":
            self.scoreboard.toggle_controls()
        else:
            self.service.handle_key(key)

    def keep_in_front(self, bring_to_front=mac_bring_to_front):
        """The camera window just showed: the scoreboard window comes to the
        front and stays on top for the rest of the game, so the camera window
        can't cover it."""
        self.root.deiconify()
        self.root.lift()
        self.root.attributes("-topmost", True)
        bring_to_front(self.root.title())

    def toggle_full_screen(self):
        """V: full-screen scoreboard (the detector hides its camera window), or back to the split."""
        self.full_screen = not self.full_screen
        if self.full_screen:
            self.root.attributes("-fullscreen", True)
            self.root.focus_force()
        else:
            self.root.attributes("-fullscreen", False)
            self.root.after(LEAVE_FULL_SCREEN_MS, self.restore_split)

    def restore_split(self):
        self.place_window()

    def poll(self):
        """Landing events and keys from the detector."""
        if not self.running:
            return
        if self.stop_requested:
            self.quit()
            return
        try:
            for _channel, event in self.bus.messages():
                if event["type"] == "key" and event["sender"] != SENDER:
                    self.handle_key(event["key"], from_other=True)
                if not self.running:
                    return
            self.service.read_landings()
            self.views.on_rallies(self.rallies())  # a replay's first call shows the score
            self.show_view()
        except redis.ConnectionError:
            print(NO_REDIS_MESSAGE)
            self.quit()
            return
        self.root.after(POLL_MS, self.poll)
