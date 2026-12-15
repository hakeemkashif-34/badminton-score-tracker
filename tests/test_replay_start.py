"""run_game.py --video tells the game service it's a replay: no coin toss."""

from run_game import game_service_args


def test_video_makes_the_game_service_a_replay():
    assert game_service_args(["--video", "recordings/game.mp4"]) == ["--replay"]


def test_video_with_equals_makes_the_game_service_a_replay():
    assert game_service_args(["--video=recordings/game.mp4", "--conf", "0.5"]) == ["--replay"]


def test_live_game_keeps_the_coin_toss():
    assert game_service_args([]) == []
    assert game_service_args(["--camera", "1", "--recalibrate"]) == []


def test_the_game_service_gets_the_qr_link_for_its_qr_view():
    assert game_service_args(["--video", "a.mp4"], qr_link="http://192.168.1.23:8080") == \
        ["--replay", "--qr-link", "http://192.168.1.23:8080"]
    assert game_service_args([], qr_link="http://192.168.1.23:8080") == ["--qr-link", "http://192.168.1.23:8080"]


def test_the_game_service_reads_the_qr_link():
    from run_game_service import options

    assert options(["--replay", "--qr-link", "http://192.168.1.23:8080"]).qr_link == "http://192.168.1.23:8080"
    assert options([]).qr_link == ""
