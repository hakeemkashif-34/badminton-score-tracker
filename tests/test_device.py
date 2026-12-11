"""Picking where to run the model: Apple's GPU (mps) if there is one."""

from badminton_tracker.detector.device import pick_device


def test_uses_mps_when_available():
    assert pick_device(mps_available=True) == "mps"


def test_falls_back_to_cpu():
    assert pick_device(mps_available=False) == "cpu"


def test_asking_for_cpu_wins_even_with_mps():
    assert pick_device(mps_available=True, requested="cpu") == "cpu"


def test_asking_for_mps_without_it_falls_back_to_cpu():
    assert pick_device(mps_available=False, requested="mps") == "cpu"
