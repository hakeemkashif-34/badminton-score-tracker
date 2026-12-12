"""Live camera lost: try to reopen the same iPhone every 2 seconds, give up after 60."""

import pytest

from badminton_tracker.camera.mac_cameras import (
    CONTINUITY_CAMERA,
    MacCamera,
    camera_number_for,
    camera_unique_id,
)
from badminton_tracker.referee.reconnect import (
    GIVE_UP_SECONDS,
    LOST_AFTER_SECONDS,
    RECONNECTING_MESSAGE,
    RETRY_SECONDS,
    Reconnector,
    camera_lost,
)

FACETIME = MacCamera("FaceTime HD Camera", "B-facetime", "AVCaptureDeviceTypeBuiltInWideAngleCamera")
IPHONE = MacCamera("Hakeem's iPhone Camera", "C-iphone", CONTINUITY_CAMERA)
DESK_VIEW = MacCamera("Hakeem's iPhone Desk View Camera", "A-deskview", "AVCaptureDeviceTypeDeskViewCamera")


def test_settings():
    assert RETRY_SECONDS == 2.0
    assert GIVE_UP_SECONDS == 60.0
    assert RECONNECTING_MESSAGE == "Camera lost, reconnecting..."


def test_tries_every_2_seconds_for_60_seconds():
    reconnector = Reconnector(lost_at=100.0)
    tries = []
    for i in range(0, 700):  # a tick every 0.1 s for 70 s
        now = 100.0 + i / 10
        if reconnector.should_try(now):
            tries.append(now)
        if reconnector.gave_up(now):
            break

    assert tries[0] == pytest.approx(102.0)
    assert tries[1] == pytest.approx(104.0)
    assert tries[-1] == pytest.approx(160.0)
    assert len(tries) == 30


def test_gives_up_only_after_60_seconds():
    reconnector = Reconnector(lost_at=100.0)

    assert not reconnector.gave_up(159.9)
    assert reconnector.gave_up(160.0)


def test_camera_that_stopped_is_lost():
    assert camera_lost(stopped=True, seconds_since_last_frame=0.0)


def test_camera_with_no_picture_for_2_seconds_is_lost():
    assert LOST_AFTER_SECONDS == 2.0
    assert camera_lost(stopped=False, seconds_since_last_frame=2.0)
    assert not camera_lost(stopped=False, seconds_since_last_frame=1.0)


def test_same_iphone_is_found_again_when_its_number_changed():
    before = [FACETIME, IPHONE]  # iPhone is camera 1
    after = [FACETIME, IPHONE, DESK_VIEW]  # Desk View sorts first, so the iPhone is camera 2

    unique_id = camera_unique_id(before, 1)

    assert unique_id == "C-iphone"
    assert camera_number_for(after, unique_id) == 2


def test_iphone_not_back_yet_gives_no_number():
    assert camera_number_for([FACETIME], "C-iphone") is None
