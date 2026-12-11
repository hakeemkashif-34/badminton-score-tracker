# Badminton Score Tracker

An iPhone films a singles badminton court, a MacBook detects where the shuttle lands, keeps the score, and calls the score and serving side out loud.

## Roadmap

1. **Milestone 1:** rules engine and a manual keyboard scoreboard. No camera or machine learning.
2. **Milestone 2:** iPhone video into the Mac, court calibration, and mapping any point in the video to a real spot on the court. No machine learning.
3. **Milestone 3:** turn recordings into labelled frames of shuttles on the floor, in YOLO format.
4. **Milestone 4 (current):** fine-tune YOLO to find a shuttle lying still on the floor (`badminton_tracker/detector`).
5. Later: services that connect the detector to the rules engine (`badminton_tracker/services`).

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
  court/geometry.py             Pixel to court metres, half, in/out, nearest line (pure, numpy only)
  court/calibration.py          Saves and loads the 4 clicked corners as JSON
  camera/video_source.py        iPhone camera or video file, camera listing
  camera/recorder.py            Records the raw video to mp4
  camera/camera_picker.py       Snapshot per camera, press a number to pick
  camera/calibration_screen.py  Click the 4 court corners
  camera/check_screen.py        Court lines over the video, click to locate a point
  camera/app.py                 The camera window and its keys
  dataset/frames.py             Saves every Nth video frame as a JPG
  dataset/yolo_labels.py        Box to YOLO label line and back
  dataset/progress.py           Which frames are labelled, so labelling resumes
  dataset/split.py              Train/val split by video, writes data.yaml
  dataset/label_screen.py       The labelling window
  detector/detector.py          Loads models/shuttle.pt, returns shuttle boxes for a frame
  detector/matching.py          Found / missed / false alarm counts, box overlap (IoU)
  detector/device.py            Apple GPU (mps) if available, else CPU
  services/                     Placeholder for a later milestone
tests/                          pytest tests, one file per rule area
run_scoreboard.py               Starts the scoreboard
run_camera.py                   Starts the camera, calibration and check screen
run_extract.py                  Saves frames from recordings/ for labelling
run_label.py                    Opens the labelling window
run_split.py                    Splits labelled frames into train and val
run_train.py                    Trains the shuttle detector, saves models/shuttle.pt
run_evaluate.py                 Scores the model on the val frames, saves examples
run_detect.py                   Shows the model's boxes on live video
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

## Run the camera

The iPhone 14 connects to the MacBook through Continuity Camera and shows up as a webcam. Keep the iPhone near the Mac, on the same Apple ID, with Wi-Fi and Bluetooth on.

```bash
python run_camera.py
```

A window shows a snapshot from each camera with its number. Press the number of the iPhone.

The first time you run it from a terminal, macOS asks for Camera access. If no cameras are found, turn on Camera access for your terminal app in System Settings, Privacy and Security, Camera, then restart the terminal.

Other ways to start:

| Command | What it does |
| --- | --- |
| `python run_camera.py --camera 1` | Use camera 1 and skip the picker |
| `python run_camera.py --video match.mp4` | Use a recorded video instead of a camera. It loops at the end. |
| `python run_camera.py --recalibrate` | Click the court corners again |

The camera asks for 3840x2160 first, then 1920x1080. The resolution it really gives is shown in the status bar at the bottom of the window.

### Calibration

On the first run, click the 4 corners of the singles court, in this order:

```
1 +-----------+-----------+ 2
  |  Player A |  Player B |
4 +-----------+-----------+ 3
          camera
```

1. Top-left (far left)
2. Top-right (far right)
3. Bottom-right (near right)
4. Bottom-left (near left)

The screen shows which corner to click next. `Backspace` undoes the last click and `Enter` saves.

The court is 13.4 m long and 5.18 m wide, with the net in the middle of the length.

The calibration is saved and used again next time:

1. Live camera: `calibration/camera.json`
2. Video file: next to the video, for example `match.calibration.json` for `match.mp4`

A saved calibration is ignored if the video size changes. Both files are left out of git.

### Check screen

After calibration, the court lines are drawn over the video. If they sit on the real lines, the calibration is good. If not, press `C` and click the corners again.

Click anywhere on the video to see where it is, for example "Player B's half, IN, 0.4 m from the nearest line." A point on a line counts as IN. The nearest line means the closest of the 4 singles boundary lines.

| Key | Action |
| --- | --- |
| Click | Show where that point is on the court |
| `C` | Redo the calibration |
| `R` | Start or stop recording |
| `Space` | Pause or resume |
| `Q` or `Esc` | Quit |

### Recording

`R` records the raw video, without lines or text, to `recordings/YYYY-MM-DD_HH-MM-SS.mp4`. It works on both screens. Recordings use H.264 so they open in QuickTime, or mp4v if H.264 isn't available. The `recordings/` folder is left out of git.

## Make the shuttle dataset

1. Record at the court with `run_camera.py` and R. Videos go to `recordings/`.
2. Save every 15th frame of every video:

```bash
python run_extract.py
```

   a) `--every 30` saves fewer frames.
   b) `python run_extract.py recordings/a.mp4 recordings/b.mp4` uses only those videos.
   c) Running it again skips frames already saved.
3. Label the frames:

```bash
python run_label.py
```

| Key | Action |
| --- | --- |
| Click and drag | Draw a box around a shuttle. More than 1 is fine. |
| Enter | Save and next |
| N | No shuttle in this frame (saves an empty label) |
| Backspace | Undo last box |
| S | Skip without saving. It comes back next time. |
| Q | Quit. Reopen to pick up where you left off. |

4. Split into train and val (80/20) and write `dataset/data.yaml`:

```bash
python run_split.py
```

   a) Frames from the same video stay together. With only 1 video, its last 20% of frames go to val.
   b) Run it again after labelling more frames.

Folder layout:

```
dataset/
  images/unlabelled/  labels/unlabelled/   every extracted frame and its label
  images/train/       labels/train/        made by run_split.py
  images/val/         labels/val/
  data.yaml
```

`recordings/` and `dataset/` are not stored in git.

## Train the shuttle detector

1. Train. The first run downloads the small pretrained model `yolo26n.pt`.

```bash
python run_train.py
```

   a) `--epochs 50` trains for fewer passes. Training also stops by itself if val hasn't improved for 30 epochs.
   b) `--imgsz 960` is faster and uses less memory, but small shuttles get harder to see. The default is 1280.
   c) `--batch 2` if the Mac runs out of memory.
   d) `--device cpu` if Apple's GPU (mps) gives errors.
   e) The best weights are copied to `models/shuttle.pt`. Ultralytics' own output goes to `runs/`.

2. Measure it on the val frames:

```bash
python run_evaluate.py
```

   It prints how many shuttles it found, how many it missed, and how many boxes it drew on something that wasn't a shuttle, then precision, recall and mAP50. Example images go to `models/examples/`: green is the model's box, yellow is your label. Frames with mistakes come first.

   a) `--conf 0.4` only counts boxes the model is at least 40% sure of.
   b) `--iou 0.3` accepts a looser box as a find. The default 0.5 is the same rule mAP50 uses.

3. Watch it live:

```bash
python run_detect.py
```

   a) `--camera 1` or `--video recordings/a.mp4`, same as `run_camera.py`.
   b) `Q` or `Esc` quits.

Use the same `--imgsz` for all 3 commands. When the dataset changes, run `run_split.py` and then these 3 commands again.

`models/`, `runs/` and `.pt` files are not stored in git.

## Run the tests

```bash
pytest
```
