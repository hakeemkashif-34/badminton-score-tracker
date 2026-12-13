"""Every service prints each line right away, even through a pipe
(python run_game.py ... | tee recordings/after.txt)."""

import subprocess
import sys
from pathlib import Path

import pytest

FOLDER = Path(__file__).resolve().parent.parent

# Imports the script with stdout going to a pipe, then says if stdout prints
# line by line. tkinter is stubbed for machines without it: only importing is tested.
CHECK = """
import sys, types
try:
    import tkinter
except ImportError:
    sys.modules["tkinter"] = types.ModuleType("tkinter")
import {module}
print(sys.stdout.line_buffering, sys.stderr.line_buffering)
"""


@pytest.mark.parametrize("module", ["run_game", "run_detector", "run_game_service"])
def test_each_service_prints_line_by_line_through_a_pipe(module):
    result = subprocess.run([sys.executable, "-c", CHECK.format(module=module)], cwd=FOLDER,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=True)

    assert result.stdout.split() == ["True", "True"]
