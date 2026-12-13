"""A replay stops at the end of the video and shuts everything down, like Esc."""

import cv2
import numpy as np

from badminton_tracker.camera.video_source import VideoSource
from badminton_tracker.referee.playback import PlaybackClock
from badminton_tracker.services.detector_app import DetectorApp, open_source
from badminton_tracker.services.events import KEYS

FRAMES = 5


def make_video(path, frames=FRAMES):
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 30, (64, 48))
    for i in range(frames):
        writer.write(np.full((48, 64, 3), i * 40, np.uint8))
    writer.release()
    return path


def frames_until_end(source, limit=50):
    """How many frames read() gives before None, up to limit."""
    for count in range(limit):
        if source.read(wait=False) is None:
            return count
    return limit


def test_replay_source_stops_at_the_end(tmp_path):
    source = open_source(None, make_video(tmp_path / "game.mp4"))

    # The first frame was read when it opened.
    assert frames_until_end(source) == FRAMES - 1
    assert source.read(wait=False) is None


def test_other_tools_still_loop_a_video(tmp_path):
    source = VideoSource.from_file(make_video(tmp_path / "game.mp4"))

    assert frames_until_end(source) == 50


def test_replay_source_can_rewind_for_calibration(tmp_path):
    source = open_source(None, make_video(tmp_path / "game.mp4"))
    frames_until_end(source)

    source.rewind()

    assert source.read(wait=False) is not None


class FakeBus:
    def __init__(self):
        self.published = []

    def publish(self, channel, event):
        self.published.append((channel, event))


class FakeRoot:
    destroyed = False

    def destroy(self):
        self.destroyed = True


class EndedVideo:
    is_file = True
    name = "recordings/game.mp4"
    fps = 30.0

    def read(self, wait=True):
        return None


def detector_at_the_end_of_a_replay():
    """A DetectorApp with only what reading frames needs, no windows."""
    app = DetectorApp.__new__(DetectorApp)
    app.source = EndedVideo()
    app.playback = PlaybackClock(30.0)
    app.playback.seconds = 10.0  # frames are due
    app.frames_read = 0
    app.running = True
    app.bus = FakeBus()
    app.root = FakeRoot()
    return app


def test_replay_shuts_everything_down_when_the_video_runs_out(capsys):
    app = detector_at_the_end_of_a_replay()

    assert app.read_due_frames() is False

    assert app.running is False
    assert app.root.destroyed is True
    # The same as Esc: the game service, then run_game.py, stop too.
    assert app.bus.published == [(KEYS, {"type": "key", "key": "escape", "sender": "detector"})]
    assert "End of recordings/game.mp4" in capsys.readouterr().out
