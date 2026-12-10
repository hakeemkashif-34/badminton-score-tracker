# Badminton Score Tracker

An iPhone films a singles badminton court, a MacBook detects where the shuttle lands, keeps the score, and calls the score and serving side out loud.

## Roadmap

1. **Milestone 1 (current):** rules engine and a manual keyboard scoreboard. No camera or machine learning.
2. Later: iPhone camera feed (`badminton_tracker/camera`).
3. Later: shuttle landing detection (`badminton_tracker/detector`).
4. Later: services that connect the detector to the rules engine (`badminton_tracker/services`).

## Project layout

```
badminton_tracker/
  rules/singles_game.py         Rules engine (pure Python, no UI)
  scoreboard/announcer.py       Builds the spoken score call and runs macOS "say"
  scoreboard/scoreboard_window.py  Full-screen Tkinter scoreboard
  camera/  detector/  services/ Placeholders for later milestones
tests/                          pytest tests, one file per rule area
run_scoreboard.py               Starts the scoreboard
```

## Rules handled

1. Singles, Player A against Player B.
2. The rally winner scores 1 point and serves next.
3. The server serves from the right when their own score is even, and from the left when it is odd.
4. A game is won at 21 with a 2-point lead. At 29-29 the next point wins (30 is the cap).
5. You choose who serves first.
6. Undo the last point, including who was serving.

## Setup

Requires Python 3.10 or newer.

```bash
python3 -m venv .venv
```

```bash
source .venv/bin/activate
```

```bash
pip install -r requirements.txt
```

The scoreboard uses Tkinter, which comes with the python.org installer. If you use Homebrew Python and get `No module named '_tkinter'`, install it:

```bash
brew install python-tk
```

## Run the scoreboard

```bash
python run_scoreboard.py
```

| Key | Action |
| --- | --- |
| `A` | Player A won the point (at the start: Player A serves first) |
| `B` | Player B won the point (at the start: Player B serves first) |
| `U` | Undo the last point |
| `N` | New game |
| `Esc` | Quit |

After every point the score is spoken with the macOS `say` command, server's score first, for example "11 to 10. Player A serves from the left." Zero is called "love" ("Love all", "1, love"), and tied scores use "all" ("5 all"). When the game ends it says the winner, for example "Game. Player A wins, 21 to 18." On a computer without `say`, the sentence is printed instead.

## Run the tests

```bash
pytest
```
