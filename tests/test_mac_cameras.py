"""Finding the iPhone among the Mac's cameras by name.

OpenCV numbers cameras by sorting macOS's camera list by unique ID, so
the same sort gives each named camera its OpenCV number.
"""

from badminton_tracker.camera.mac_cameras import CONTINUITY_CAMERA, MacCamera, iphone_cameras, opencv_numbers

BUILT_IN = "AVCaptureDeviceTypeBuiltInWideAngleCamera"
EXTERNAL = "AVCaptureDeviceTypeExternal"

MACBOOK = MacCamera("FaceTime HD Camera", "0x1420000005ac8600", BUILT_IN)
IPHONE = MacCamera("Hakeem's iPhone Camera", "4C0A6E19-6B6F-4F0E-9E29-2E3B1C7A0D11", CONTINUITY_CAMERA)
DESK_VIEW = MacCamera("Hakeem's iPhone Desk View Camera", "0B2D3C4E-1111-2222-3333-444455556666", CONTINUITY_CAMERA)


def test_numbers_follow_opencv_sort_by_unique_id():
    numbered = opencv_numbers([IPHONE, MACBOOK])

    assert numbered == [(0, MACBOOK), (1, IPHONE)]  # "0x..." sorts before "4C..."


def test_only_the_iphone_is_kept():
    assert iphone_cameras([MACBOOK, IPHONE]) == [(1, "Hakeem's iPhone Camera")]


def test_desk_view_is_not_the_iphone_camera():
    assert iphone_cameras([MACBOOK, IPHONE, DESK_VIEW]) == [(2, "Hakeem's iPhone Camera")]


def test_iphone_found_by_name_on_older_macos():
    older = MacCamera("iPhone Camera", "ABCDEF", EXTERNAL)

    assert iphone_cameras([MACBOOK, older]) == [(1, "iPhone Camera")]


def test_no_iphone():
    assert iphone_cameras([MACBOOK]) == []


def test_two_iphones_are_both_offered():
    second = MacCamera("Old iPhone Camera", "5D000000", CONTINUITY_CAMERA)

    assert [name for _, name in iphone_cameras([MACBOOK, IPHONE, second])] == [
        "Hakeem's iPhone Camera",
        "Old iPhone Camera",
    ]


def test_no_iphone_message_says_to_lock_the_iphone():
    from badminton_tracker.camera.mac_cameras import NO_IPHONE_MESSAGE

    assert NO_IPHONE_MESSAGE == (
        "No iPhone camera found. Lock the iPhone, put it near the Mac with "
        "Wi-Fi and Bluetooth on, then try again."
    )
