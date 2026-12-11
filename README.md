# 🏸 Badminton Score Tracker

An iPhone watches a singles game, the laptop decides who won each rally, then tracks the score and who serves from which side.

## 🔢 Milestone 1: Scoreboard

The scoring and serving rules, built test-first, plus a scoreboard that speaks the score out loud and highlights which side is serving. The video shows a full game to 21.

https://github.com/user-attachments/assets/531bc82f-af49-4d8a-9720-1ba69918a50e

## 📐 Milestone 2: Court Calibration

An iPhone films the court, I click its 4 corners, and the app maps any spot to Player A's or Player B's half, IN or OUT. I used a taped court in my basement as the demo.

https://github.com/user-attachments/assets/9667e34e-237f-43b0-bc2f-344f443cf421

## 🎥 Milestone 3: Film and Label

I recorded myself dropping shuttles all over the court, cut the video into photos, then drew a box around every shuttle on the floor. The boxes teach the model what a shuttle looks like.

https://github.com/user-attachments/assets/16f93884-94df-4a02-ab68-3064a84266fd

![Labelling screen](https://github.com/user-attachments/assets/52256e1c-4754-4901-bf0d-0bb52c5b9e79)

## 🎯 Milestone 4: Shuttle Detector

I fine-tuned a small YOLO model on my labelled photos, on my MacBook's GPU, in about 12 minutes. The screenshot shows training: each pass it checks itself on photos it never trained on.

![Training](https://github.com/user-attachments/assets/6ef6b605-c0b8-4b78-886c-5e5742973a82)

It found 10 of 11 shuttles in the test photos, and 20 of 20 in a live test with 0 wrong boxes.

https://github.com/user-attachments/assets/4e336baf-8752-46cd-8564-938ab48a7f5c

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
