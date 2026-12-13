"""run_game.py --video tells the game service it's a replay: no coin toss."""

from run_game import game_service_args


def test_video_makes_the_game_service_a_replay():
    assert game_service_args(["--video", "recordings/game.mp4"]) == ["--replay"]


def test_video_with_equals_makes_the_game_service_a_replay():
    assert game_service_args(["--video=recordings/game.mp4", "--conf", "0.5"]) == ["--replay"]


def test_live_game_keeps_the_coin_toss():
    assert game_service_args([]) == []
    assert game_service_args(["--camera", "1", "--recalibrate"]) == []
