"""The camera window's title.

    live camera                          -> "Badminton Live"
    recordings/2026-12-11_16-04-07.mp4   -> "Badminton Recording, December 11, 2026"
"""

import re
from datetime import date
from pathlib import Path

DATE_IN_NAME = re.compile(r"(\d{4})-(\d{2})-(\d{2})")


def window_title(video_path):
    if not video_path:
        return "Badminton Live"
    match = DATE_IN_NAME.search(Path(video_path).stem)
    if match:
        try:
            day = date(*(int(part) for part in match.groups()))
        except ValueError:
            day = None
        if day is not None:
            return f"Badminton Recording, {day:%B} {day.day}, {day.year}"
    return "Badminton Recording"
