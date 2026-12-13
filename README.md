# 🏸 Badminton Score Tracker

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

## Next

Milestone 6 splits it into separate services (Go, Redis, WebSockets), so the score can also show on a phone.
