# 🏸 Badminton Score Tracker

An iPhone watches a singles game, the laptop decides who won each rally, then tracks the score and who serves from which side.

## 🔢 Milestone 1: Scoreboard

The scoring and serving rules, built test-first, plus a scoreboard that speaks the score out loud and highlights which side is serving. The video shows a full game to 21.

{{SCOREBOARD_VIDEO}}

## 📐 Milestone 2: Court Calibration

An iPhone films the court, I click its 4 corners, and the app maps any spot to Player A's or Player B's half, IN or OUT. I used a taped court in my basement as the demo.

{{CALIBRATION_VIDEO}}

## 🎥 Milestone 3: Film and Label

I recorded myself dropping shuttles all over the court, cut the video into photos, then drew a box around every shuttle on the floor. The boxes teach the model what a shuttle looks like.

{{DROPPING_VIDEO}}

![Labelling screen]({{LABELLING_SCREENSHOT}})

## 🎯 Milestone 4: Shuttle Detector

I fine-tuned a small YOLO model on my labelled photos, on my MacBook's GPU, in about 12 minutes. The screenshot shows training: each pass it checks itself on photos it never trained on.

![Training]({{TRAINING_SCREENSHOT}})

It found 10 of 11 shuttles in the test photos, and 20 of 20 in a live test with 0 wrong boxes.

{{LIVE_VIDEO}}

## Next

Milestone 5 connects everything so it scores a real game on its own.

## Run it

Setup (Python 3.10 or newer):

```bash
python3 -m venv .venv
```

```bash
source .venv/bin/activate
```

```bash
pip install -r requirements.txt
```

```bash
pytest
```

1. Scoreboard

```bash
python run_scoreboard.py
```

2. Court calibration

```bash
python run_camera.py
```

3. Film and label

```bash
python run_extract.py
```

```bash
python run_label.py
```

```bash
python run_split.py
```

4. Shuttle detector

```bash
python run_train.py
```

```bash
python run_evaluate.py
```

```bash
python run_detect.py
```
