"""Playing a video at its real speed, skipping frames when the detector is slow."""

from badminton_tracker.referee.playback import PlaybackClock, detection_rate

FPS = 30


def test_first_call_takes_one_frame():
    clock = PlaybackClock(FPS)

    assert clock.frames_to_take(now=100.0, frames_read=0) == 1


def test_fast_detector_takes_one_frame_at_a_time():
    clock = PlaybackClock(FPS)
    frames_read = 0
    taken = []
    for i in range(30):
        count = clock.frames_to_take(now=100.0 + i / FPS, frames_read=frames_read)
        frames_read += count
        taken.append(count)

    assert taken == [1] * 30


def test_waits_when_the_next_frame_is_not_due_yet():
    clock = PlaybackClock(FPS)

    clock.frames_to_take(now=100.0, frames_read=0)

    assert clock.frames_to_take(now=100.01, frames_read=1) == 0


def test_slow_detector_skips_frames_to_stay_at_real_speed():
    clock = PlaybackClock(FPS)
    clock.frames_to_take(now=100.0, frames_read=0)

    # The detector took 0.1 s, so 3 frames are due: skip 2, show the third.
    assert clock.frames_to_take(now=100.1, frames_read=1) == 3


def test_one_second_of_wall_time_is_one_second_of_video():
    clock = PlaybackClock(FPS)
    frames_read = 0
    for i in range(11):  # a detector at 10 frames per second
        frames_read += clock.frames_to_take(now=100.0 + i * 0.1, frames_read=frames_read)

    assert frames_read == 31  # frame 1 at 0 s, frame 31 at 1 s


def test_pause_stops_the_video_clock():
    clock = PlaybackClock(FPS)
    clock.frames_to_take(now=100.0, frames_read=0)
    clock.pause()

    # 60 seconds paused for the coin toss, then play resumes where it was.
    assert clock.frames_to_take(now=160.0, frames_read=1) == 0
    assert clock.frames_to_take(now=160.0 + 1 / FPS, frames_read=1) == 1


def test_detection_rate():
    assert detection_rate(frames_detected=50, seconds=5.0) == 10.0
