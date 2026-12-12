"""Camera window on the left, scoreboard on the right, filling the screen."""

from badminton_tracker.referee.screen_split import split_screen

AIR = (1440, 900)


def test_camera_takes_the_left_two_thirds_at_full_height():
    camera, _ = split_screen(*AIR)

    assert (camera.x, camera.y, camera.width, camera.height) == (0, 0, 960, 900)


def test_scoreboard_takes_the_rest():
    _, scoreboard = split_screen(*AIR)

    assert (scoreboard.x, scoreboard.y, scoreboard.width, scoreboard.height) == (960, 0, 480, 900)


def test_no_gap_and_no_overlap():
    for width, height in [AIR, (1512, 982), (2560, 1440), (1366, 768)]:
        camera, scoreboard = split_screen(width, height)

        assert camera.x == 0
        assert camera.width + scoreboard.width == width
        assert scoreboard.x == camera.width
        assert camera.height == scoreboard.height == height
