"""Save every Nth frame of a video as a JPG.

File names are <video name>__f<frame number>.jpg, for example
2026-12-11_19-30-00__f000150.jpg. The double underscore lets the
splitter tell which video a frame came from.
"""

from pathlib import Path

import cv2

SEPARATOR = "__f"
JPG_QUALITY = 95


def frame_filename(video_path, frame_index):
    return f"{Path(video_path).stem}{SEPARATOR}{frame_index:06d}.jpg"


def video_name_from_filename(name):
    return Path(name).stem.rsplit(SEPARATOR, 1)[0]


def extract_frames(video_path, out_folder, every=15):
    """Number of new JPGs saved. Frames already saved are left alone."""
    if every < 1:
        raise ValueError("every must be 1 or more")
    out_folder = Path(out_folder)
    out_folder.mkdir(parents=True, exist_ok=True)
    capture = cv2.VideoCapture(str(video_path))
    if not capture.isOpened():
        raise RuntimeError(f"Can't open video: {video_path}")

    saved = 0
    index = 0
    try:
        while True:
            if index % every == 0:
                ok, frame = capture.read()
                if not ok:
                    break
                path = out_folder / frame_filename(video_path, index)
                if not path.exists():
                    cv2.imwrite(str(path), frame, [cv2.IMWRITE_JPEG_QUALITY, JPG_QUALITY])
                    saved += 1
            elif not capture.grab():
                break
            index += 1
    finally:
        capture.release()
    return saved
