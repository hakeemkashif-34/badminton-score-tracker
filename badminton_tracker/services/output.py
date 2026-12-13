"""Print each line right away, even when the output goes through a pipe
(python run_game.py ... | tee recordings/after.txt). Python otherwise
holds piped output back until a lot of it has built up."""

import sys


def print_line_by_line():
    sys.stdout.reconfigure(line_buffering=True)
    sys.stderr.reconfigure(line_buffering=True)
