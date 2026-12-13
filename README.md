# 🏸 Badminton Score Tracker

[![CI](https://github.com/hakeemkashif-34/badminton-score-tracker/actions/workflows/ci.yml/badge.svg)](https://github.com/hakeemkashif-34/badminton-score-tracker/actions/workflows/ci.yml)

An iPhone watches a singles game, the laptop decides who won each rally, then tracks the score and who serves from which side.

## 🔢 Milestone 1: Scoreboard

The scoring and serving rules, built test-first, plus a scoreboard that speaks the score out loud and highlights which side is serving. A game now starts with a coin toss for who serves first, and the scoreboard can sit beside the camera or fill the screen. The video shows a full game to 21.

https://github.com/user-attachments/assets/531bc82f-af49-4d8a-9720-1ba69918a50e

## 📐 Milestone 2: Court Calibration

An iPhone films the court, I click its 4 corners, and the app maps any spot to Player A's or Player B's half, IN or OUT. I used a taped court in my basement as the demo.

https://github.com/user-attachments/assets/9667e34e-237f-43b0-bc2f-344f443cf421

## 🎥 Milestone 3: Film and Label

I recorded myself dropping shuttles all over the court, cut the video into photos, then drew a box around every shuttle on the floor. The boxes teach the model what a shuttle looks like, and now the model pre-labels new photos so I only check and fix its boxes.

https://github.com/user-attachments/assets/16f93884-94df-4a02-ab68-3064a84266fd

![Labelling screen](https://github.com/user-attachments/assets/52256e1c-4754-4901-bf0d-0bb52c5b9e79)

## 🎯 Milestone 4: Shuttle Detector

I fine-tuned a small YOLO model on my labelled photos, on my MacBook's GPU, in about 12 minutes. The screenshot shows training: each pass it checks itself on photos it never trained on.

![Training](https://github.com/user-attachments/assets/6ef6b605-c0b8-4b78-886c-5e5742973a82)

It found 10 of 11 shuttles in the test photos, and 20 of 20 in a live test with 0 wrong boxes.

https://github.com/user-attachments/assets/4e336baf-8752-46cd-8564-938ab48a7f5c

## 🏸 Milestone 5: Live Scoring

The detector, calibration, rules engine and voice now score a live game by themselves: once the shuttle sits still for 1 second, the app calls IN or OUT and which half, awards the point and says the score. I retrained the detector on 816 labelled photos (135 boxed by hand, the other 681 pre-labelled by the model and checked by me), and it passed a 10-out-of-10 landing spot test covering IN and OUT on both halves.

![Labelling screen](https://github.com/user-attachments/assets/75324c1e-b513-4d40-9124-c151160a818c)

![10-spot test plan](https://github.com/user-attachments/assets/4b199d48-0a12-496e-a522-0c2ffa240240)

## 📱 Milestone 6: Services and Phone Scoreboard

The app is now split into separate services that talk through Redis, and the live score shows on any phone on the same Wi-Fi.

1. Detector service (Python, on the Mac): runs the camera, calibration, shuttle detector and landing rules. When it decides a landing, it sends a landing event (side, IN or OUT, distance, time).
2. Game service (Python, on the Mac): scores each landing with the rules engine and sends a score event after every point. It keeps the live game in Redis, so if it restarts it picks up the same score. It also runs the scoreboard window, the voice, the coin toss and the keys.
3. Scoreboard server (Go, in Docker): pushes each score event to connected phones over WebSockets, and serves the phone scoreboard page.
4. Redis (in Docker): carries the events between the services and holds the live game state.

### Run a game

1. Open Docker Desktop and wait until it says it's running.
2. Start everything with one command:

```bash
python run_game.py
```

3. The terminal prints the phone address, for example `Phone scoreboard: open http://192.168.1.23:8080 on your phone`. Open it on a phone on the same Wi-Fi as the Mac.
4. Press F to flip the coin and play.
5. Press Esc in either window to shut everything down, including the Docker containers.

To replay a recording, add `--video recordings/<name>.mp4`. A replay starts by itself with Player A serving, and everything shuts down when the video ends.

## ☁️ Milestone 7: Cloud, CI and Dashboard

The project now tests itself on GitHub, keeps recordings and models in AWS, can train on a cloud GPU, and shows a live dashboard during a game. Scoring is the same as Milestone 6.

### CI/CD with GitHub Actions

1. On every push and pull request: all Python tests (with Redis) and all Go tests.
2. On every merge to main: the Go scoreboard Docker image is built and pushed to `ghcr.io/hakeemkashif-34/badminton-scoreboard`.

### AWS with Terraform

Everything is in `terraform/`, in region us-east-2. The state file stays on my Mac and is ignored by git. Terraform uses my login from `aws configure`, so no keys are in the repo.

1. S3 bucket: recordings, call pictures, training data and models. Private, with encryption on.
2. Budget alert: an email if spending goes over $10 USD in a month.
3. GPU training machine (g4dn.xlarge): off by default, only created during a training run.

Set it up once:

```bash
terraform -chdir=terraform init
```

```bash
terraform -chdir=terraform apply
```

### Upload a game to S3

```bash
python run_upload.py recordings/2026-12-13_18-05-09.mp4
```

Or add `--upload` to `python run_game.py`, and a live game uploads its recording, calibration file and call pictures by itself when it ends with Esc. It's off by default, and a replay is never uploaded.

### Train on a cloud GPU

This needs a paid AWS plan with GPU access. One command uploads `dataset/` to S3, turns on the GPU machine, trains there, saves the new `shuttle.pt` to S3 and turns the machine off:

```bash
python run_cloud_train.py
```

The machine powers itself off when training ends, and after 2 hours no matter what. Powering off deletes it. Then download the new model:

```bash
python run_download_model.py
```

It's saved as `models/shuttle-<run>.pt`. `models/shuttle.pt` is never replaced automatically.

### Monitoring dashboard

`python run_game.py` also starts Prometheus and Grafana in Docker and prints `Dashboard: open http://localhost:3000 on this Mac`. The dashboard opens with no login and no setup, and it's saved as code in `monitoring/`.

1. Detector: frames per second, shuttles found, shuttles ignored (in hands, too far outside).
2. Game service: calls made, IN vs OUT, time from stop to call.
3. Scoreboard server: phones connected.
