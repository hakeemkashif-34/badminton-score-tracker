"""Find the iPhone (Continuity Camera) among the Mac's cameras, by name.

OpenCV only numbers cameras. On a Mac it gets them from AVFoundation
(the video and muxed devices), sorts them by unique ID, and the position
in that sorted list is the camera number. Asking AVFoundation for the
same list, with names, and sorting it the same way gives each named
camera its OpenCV number.
"""

from typing import NamedTuple

CONTINUITY_CAMERA = "AVCaptureDeviceTypeContinuityCamera"

# Continuity Camera only works with the iPhone locked.
NO_IPHONE_MESSAGE = (
    "No iPhone camera found. Lock the iPhone, put it near the Mac with "
    "Wi-Fi and Bluetooth on, then try again."
)


class MacCamera(NamedTuple):
    name: str
    unique_id: str
    device_type: str


def opencv_numbers(cameras):
    """[(OpenCV camera number, camera)], in OpenCV's order."""
    return list(enumerate(sorted(cameras, key=lambda camera: camera.unique_id)))


def is_iphone(camera):
    """The iPhone's main camera. Its Desk View camera is left out."""
    if "desk view" in camera.name.lower():
        return False
    return camera.device_type == CONTINUITY_CAMERA or "iphone" in camera.name.lower()


def iphone_cameras(cameras):
    """[(OpenCV camera number, name)] for each iPhone camera."""
    return [(number, camera.name) for number, camera in opencv_numbers(cameras) if is_iphone(camera)]


def list_mac_cameras():
    """Every camera macOS reports, the same list OpenCV uses.

    Needs pyobjc-framework-AVFoundation (in requirements.txt, Mac only).
    """
    from AVFoundation import AVCaptureDevice, AVMediaTypeMuxed, AVMediaTypeVideo

    devices = list(AVCaptureDevice.devicesWithMediaType_(AVMediaTypeVideo))
    devices += list(AVCaptureDevice.devicesWithMediaType_(AVMediaTypeMuxed))
    return [
        MacCamera(str(device.localizedName()), str(device.uniqueID()), str(device.deviceType()))
        for device in devices
    ]
