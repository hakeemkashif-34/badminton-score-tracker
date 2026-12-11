"""Save every Nth frame as a JPG: python run_extract.py [--every N] [videos...]

With no videos, uses every .mp4 and .mov in recordings/. Frames go to
dataset/images/unlabelled/. Running it again skips frames already saved.
"""

import argparse
import sys
from pathlib import Path

from badminton_tracker.dataset.frames import extract_frames

RECORDINGS_FOLDER = Path("recordings")
OUTPUT_FOLDER = Path("dataset/images/unlabelled")
VIDEO_TYPES = (".mp4", ".mov")


def main():
    parser = argparse.ArgumentParser(description="Save every Nth frame of the videos")
    parser.add_argument("--every", type=int, default=15, help="save every Nth frame (default 15)")
    parser.add_argument("videos", nargs="*", help="video files (default: all in recordings/)")
    args = parser.parse_args()
    if args.every < 1:
        sys.exit("--every must be 1 or more")

    videos = [Path(v) for v in args.videos] or sorted(
        p for p in RECORDINGS_FOLDER.glob("*") if p.suffix.lower() in VIDEO_TYPES
    )
    if not videos:
        sys.exit(f"No videos found in {RECORDINGS_FOLDER}/")

    total = 0
    for video in videos:
        if not video.exists():
            print(f"Not found: {video}")
            continue
        saved = extract_frames(video, OUTPUT_FOLDER, args.every)
        print(f"{video.name}: {saved} new frames")
        total += saved
    count = len(list(OUTPUT_FOLDER.glob("*.jpg")))
    print(f"{total} new frames saved. {count} frames in {OUTPUT_FOLDER}/")


if __name__ == "__main__":
    main()
