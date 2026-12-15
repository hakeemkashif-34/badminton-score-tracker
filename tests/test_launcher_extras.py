"""run_game.py's Milestone 8 options:

    --k8s           Redis, the scoreboard, match history, rules service and
                    dashboard in a local kind cluster instead of Docker Compose
    --no-dashboard  skip Prometheus and Grafana
    --upload        as before

After Esc (or the end of a replay) the phone page stays up with the match
report until Enter is pressed.
"""

from run_game import (
    compose_args,
    launcher_args,
    launcher_options,
    recording_s3_path,
    report_message,
    should_show_report,
    wait_for_enter,
)


def test_plain_run_game_is_compose_with_the_dashboard():
    detector_args, options = launcher_options(["--camera", "1"])

    assert detector_args == ["--camera", "1"]
    assert options.k8s is False
    assert options.dashboard is True
    assert options.upload is False


def test_upload_still_works_the_same():
    detector_args, options = launcher_options(["--upload"])

    assert detector_args == []
    assert options.upload is True
    assert options.k8s is False


def test_k8s_and_no_dashboard_are_not_passed_to_the_detector():
    detector_args, options = launcher_options(["--k8s", "--no-dashboard", "--upload", "--video", "a.mp4"])

    assert detector_args == ["--video", "a.mp4"]
    assert options.k8s is True
    assert options.dashboard is False
    assert options.upload is True


def test_old_launcher_args_still_strips_every_launcher_flag():
    assert launcher_args(["--k8s", "--no-dashboard", "--conf", "0.5"]) == (["--conf", "0.5"], False)


def test_compose_starts_the_dashboard_unless_asked_not_to():
    assert compose_args(dashboard=True) == ["--profile", "dashboard"]
    assert compose_args(dashboard=False) == []


def test_recording_s3_path_is_the_video():
    keys = ["recordings/2026-12-12_21-53-57/2026-12-12_21-53-57.mp4",
            "recordings/2026-12-12_21-53-57/2026-12-12_21-53-57.calibration.json"]

    assert recording_s3_path("my-bucket", keys) == \
        "s3://my-bucket/recordings/2026-12-12_21-53-57/2026-12-12_21-53-57.mp4"


def test_report_is_shown_after_esc_or_the_end_of_a_replay_only():
    assert should_show_report(0) is True
    assert should_show_report(1) is False  # the detector crashed
    assert should_show_report(None) is False  # Ctrl+C


def test_report_message_gives_the_phone_address():
    message = report_message("http://192.168.1.23:8080")

    assert "http://192.168.1.23:8080" in message
    assert "Enter" in message


def test_wait_for_enter_returns_on_enter_and_on_ctrl_c():
    assert wait_for_enter("x", read=lambda prompt: "", flush=lambda: None) is None

    def ctrl_c(prompt):
        raise KeyboardInterrupt

    assert wait_for_enter("x", read=ctrl_c, flush=lambda: None) is None

    def closed(prompt):
        raise EOFError

    assert wait_for_enter("x", read=closed, flush=lambda: None) is None
