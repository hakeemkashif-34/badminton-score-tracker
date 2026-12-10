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
  rules/court_layout.py         Serving quadrant as seen from the camera
  config.py                     Voice and speaking rate settings
  scoreboard/announcer.py       Builds the spoken score call and runs macOS "say"
  scoreboard/scoreboard_window.py  Full-screen Tkinter scoreboard (keys and panels)
  scoreboard/theme.py           Player colours, court colours and fonts
  scoreboard/drawing.py         Canvas helpers: rounded boxes, colour blending, shuttle icon
  camera/  detector/  services/ Placeholders for later milestones
tests/                          pytest tests, one file per rule area
run_scoreboard.py               Starts the scoreboard
```

## Rules handled

1. Singles, Player A against Player B.
2. The rally winner scores 1 point and serves next.
3. The server serves from their right side when their own score is even, and from their left side when it is odd. Left and right are from the server's own point of view, facing the net.
4. A game is won at 21 with a 2-point lead. At 29-29 the next point wins (30 is the cap).
5. You choose who serves first.
6. Undo the last point, including who was serving.

## Court layout and serving quadrant

Seen from the camera, which sits below the bottom edge of the image, the net runs down the middle. Player A is on the left half and Player B is on the right half.

```
+-----+-----+
|  1  |  2  |
+-----+-----+
|  3  |  4  |
+-----+-----+
   A     B
    camera
```

| Server | Their side | Quadrant |
| --- | --- | --- |
| Player A | left | 1 |
| Player A | right | 3 |
| Player B | left | 4 |
| Player B | right | 2 |

The scoreboard draws the court this way and fills the server's service court (the quadrant they serve from) in their colour.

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
| `H` | Show or hide the controls panel (same as the Controls button, bottom right) |
| `Esc` | Quit |

The screen has 3 panels, top to bottom:

1. **Score:** a card per player. Player A is blue and Player B is orange. The server's card glows and shows a SERVING badge.
2. **Court:** the court from the camera's view, drawn to real proportions. The serving quadrant is filled in the server's colour, with a shuttle in it.
3. **Message:** who serves from which side, or who won the game.

The layout scales to the screen height and stays centred on any screen size.

After every point the score is spoken with the macOS `say` command, server's score first, for example "11 to 10. Player A serves from the left side." Zero is called "love" ("Love all", "1, love"), and tied scores use "all" ("5 all"). When the game ends it says the winner, for example "Game. Player A wins, 21 to 18." On a computer without `say`, the sentence is printed instead.

## Voice settings

The voice and speaking rate are set in `badminton_tracker/config.py`:

1. `PREFERRED_VOICE = "Evan (Enhanced)"`. If this voice isn't installed, the Mac's system default voice is used. To list the installed voices, run `say -v '?'`.
2. `SPEAKING_RATE_WORDS_PER_MINUTE = 150`.

## Run the tests

```bash
pytest
```
