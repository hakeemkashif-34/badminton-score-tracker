<p align="center">
  <img src="docs/live-game.png" alt="The live camera view with the court lines, next to the scoreboard">
</p>
<p align="center"><em>The live camera view with the court lines, next to the scoreboard.</em></p>

# 🏸 Badminton Score Tracker

[![CI](https://github.com/hakeemkashif-34/badminton-score-tracker/actions/workflows/ci.yml/badge.svg)](https://github.com/hakeemkashif-34/badminton-score-tracker/actions/workflows/ci.yml)

An iPhone watches a singles game, the laptop decides who won each rally, then tracks the score and who serves from which side.

<p align="center">
  <img src="docs/overview.png" width="700" alt="Overview: an iPhone on a tripod films 2 players, and the laptop shows and speaks the score">
</p>

## 🎬 Demo

<p align="center">
  <img src="https://github.com/user-attachments/assets/8b7e314c-0464-4694-a0a1-1476d79fc3c5" width="420" alt="The start-up window on the Mac with the QR code">
</p>
<p align="center"><em>The start-up window on the Mac: scan it to follow the game live on your phone.</em></p>

<p align="center">
  <img src="https://github.com/user-attachments/assets/778c57a6-5634-4483-a8ea-3d287ce4e5e4" width="280" alt="The phone scoreboard after the game ended">
</p>
<p align="center"><em>The phone scoreboard after the game ended: the final score, with the View Report button.</em></p>

<p align="center">
  <img src="https://github.com/user-attachments/assets/09bdc095-541f-4041-b735-6471a3983198" width="280" alt="The match report, first page">
  <img src="https://github.com/user-attachments/assets/c0995a09-42d1-441a-9065-2137ba7b076d" width="280" alt="The match report, second page">
</p>
<p align="center"><em>The match report: the court map of every landing, each player's points won and lost, longest streak, and the AI summary.</em></p>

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

1. Final model: found 52 of 52 test shuttles, with precision 0.94, recall 0.99 and mAP50 0.99.
2. Live speed: 13 to 18 frames per second on a MacBook Air M1 with 8 GB, and about 1 second from the shuttle stopping to the call.

![Labelling screen](https://github.com/user-attachments/assets/75324c1e-b513-4d40-9124-c151160a818c)

![10-spot test plan](https://github.com/user-attachments/assets/4b199d48-0a12-496e-a522-0c2ffa240240)

## 📱 Milestone 6: Services and Phone Scoreboard

The app is now split into separate services that talk through Redis, and the live score shows on any phone on the same Wi-Fi.

1. Detector service (Python, on the Mac): runs the camera, calibration, shuttle detector and landing rules. When it decides a landing, it sends a landing event (side, IN or OUT, distance, time).
2. Game service (Python, on the Mac): scores each landing with the rules engine and sends a score event after every point. It keeps the live game in Redis, so if it restarts it picks up the same score. It also runs the scoreboard window, the voice, the coin toss and the keys.
3. Scoreboard server (Go, in Docker): pushes each score event to connected phones over WebSockets, and serves the phone scoreboard page.
4. Redis (in Docker): carries the events between the services and holds the live game state.

Zero regressions: after the split into services, the same recording gave the same 17 of 17 calls.

### Run a game

1. Open Docker Desktop and wait until it says it's running.
2. Start everything with one command:

```bash
python run_game.py
```

3. The windows place themselves: the camera window on the left 2/3 of the screen and the scoreboard window on the right 1/3, full height, below the menu bar and above the Dock, and each is brought to the front. Each prints one line in the terminal with where it was placed and the screen size it used. The scoreboard window opens on a big QR code: scan it with the phone camera to open the phone scoreboard (the phone must be on the same Wi-Fi). It switches to the score by itself when F flips the coin, or at the first call in a replay. The Score button (top right of the QR view) and the QR button switch by hand. The terminal prints the link, `http://badminton.local`. The name is published with Bonjour (mDNS), and the scoreboard is also on port 80 so the link needs no port. If port 80 is in use the link is `http://badminton.local:8080`, and if Bonjour doesn't work on the network it's the Mac's IP address, for example `http://192.168.1.23:8080`. The QR code always opens the IP address link.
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
python run_download_model.py --run <id>
```

`<id>` is the run to download.

It's saved as `models/shuttle-<run>.pt`. `models/shuttle.pt` is never replaced automatically.

First cloud training run:

1. Setup: AWS g4dn.xlarge with a Tesla T4, 816 photos, image size 960.
2. Training: 84 epochs in about 20 minutes. It stopped early and kept the best epoch (54).
3. Result: found 51 of 52 shuttles, with precision 0.91, recall 0.96 and mAP50 0.97. The MacBook model scored higher, so it stayed as the live model.

### Monitoring dashboard

`python run_game.py` also starts Prometheus and Grafana in Docker and prints `Dashboard: open http://localhost:3000 on this Mac`. The dashboard opens with no login and no setup, and it's saved as code in `monitoring/`.

1. Detector: frames per second, shuttles found, shuttles ignored (in hands, too far outside).
2. Game service: calls made, IN vs OUT, time from stop to call.
3. Scoreboard server: phones connected.

## 🤖 Milestone 8: Rules Assistant, Match History, gRPC and Kubernetes

The phone page can now answer rules questions from the official rulebook and shows a match report after each game. Every match is saved in DynamoDB, the services talk over gRPC, and everything in Docker can run in Kubernetes instead. Scoring is the same as Milestone 7: landings still go from the detector to the game service through Redis, and the landing, IN/OUT and timing rules are unchanged. The same recording again gave the same 17 of 17 calls.

### Run a game

Same as before:

```bash
python run_game.py --upload
```

1. When the game ends with Esc, called "End game" in the Controls panel and the terminal (or a replay ends), the match is saved to DynamoDB and the phone shows a "View Report" button. Press Enter in the terminal when you're done to stop everything. Keys pressed before that message are ignored, so an early Enter can't skip the report.
2. Add `--no-dashboard` to skip Prometheus and Grafana if the Mac slows down.
3. Add `--k8s` to run the services in a local Kubernetes cluster instead of Docker Compose.

### Rulebook assistant (LLM with RAG)

1. Put the BWF Laws of Badminton PDF in `rules/`. Git ignores it.
2. The first time, the PDF is split into chunks, each tagged with its law number, and a free local model (BAAI/bge-small-en-v1.5) turns them into embeddings, saved in `rules/index/`.
3. For each question, the closest chunks are found and only those are sent to the Claude API, which answers from them and names the law it used. The law is checked, and shown in the terminal, but not on the phone.
4. If the rulebook doesn't cover it, or Claude names a law it wasn't given, the answer is "The rulebook doesn't cover this" instead of a guess.

On the phone, tap "Rules" in the bottom right corner to open the "Ask the rules" box just above it, and tap it again to close it. The scores shrink to make room, so the box never covers them or the serve message. Type the question, or tap the mic to ask by voice where the browser allows it (browsers only allow the mic on https pages, so on the plain http scoreboard it stays hidden). The answer is shown as Question, Answer (short and direct) and Why (1 or 2 sentences).

Or ask from the terminal:

```bash
python run_rules.py "I smashed, then my racket hit the net. Is it my point?"
```

The API key is read from `ANTHROPIC_API_KEY`, exported or in a `.env` file in the project folder. Git ignores `.env`.

### Match report

When a game ends, the phone page shows a "View Report" button. Tapping it shows the "🏸 Match Report" on its own, without the scoreboard, and without the final score. From top to bottom:

1. A court map, sideways, with every landing as a dot, green for IN and red for OUT, and each player's half labelled.
2. For each player: points won (by landing it IN, and because the opponent hit it OUT), points lost (by hitting it out of bounds, and because the opponent landed it IN on their side), and the longest streak of points.
3. An "AI Summary" in plain words: close or one-sided, finished or not, the run that changed the game, and anything that stands out, like a lot of OUT shots. Claude writes it from the stats only, without the score. If it gives the score, a number that isn't in the stats, or a list of numbers, or there's no API key, a plain summary is shown instead, headed "Summary".

### Match history in DynamoDB

Each match is saved with its date, final score, winner, every call (who won the rally, IN or OUT, which half, where it landed, and which line if OUT) and the S3 path of the recording if it was uploaded. Replays are saved too, marked REPLAY. The table is in `terraform/dynamodb.tf`, in us-east-2, with on-demand billing.

```bash
python run_history.py
```

### gRPC

All messages are in `proto/`. `proto/generate.sh` remakes the code.

1. Game service (Python) to match history service (Go): save a match.
2. Scoreboard server (Go) to rules service (Python): rules questions and match reports.
3. Detector to game service: still Redis, because it decides the score.

### Kubernetes

`python run_game.py --k8s` makes a local kind cluster and runs Redis, the Go scoreboard, the Go match history service, the rules service, Prometheus and Grafana in it (`k8s/`). The detector and game service stay on the Mac for the camera, the windows and the voice. The cluster is deleted when the game ends, so it only uses memory during a game. Without `--k8s`, everything runs in Docker Compose like before.

### Tests

769 Python tests, written before the code, plus Go tests for both Go services.

The match history tests use DynamoDB Local in Docker, never the real AWS account:

```bash
docker run -d -p 8000:8000 amazon/dynamodb-local
```

CI runs it too, with the Go tests of both Go services.

## Known limitations

1. The detector was trained on one floor (my basement). On a real court with many painted lines, it needs new photos from that court to be retrained.
2. `--k8s` hasn't been run on my Mac yet.
