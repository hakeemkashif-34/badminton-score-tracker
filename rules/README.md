# Rulebook

Put the official BWF Laws of Badminton PDF here, for example
`rules/Laws of Badminton.pdf`. Git ignores it.

The first time it's used, `python run_rules.py` (or the rules service in
`python run_game.py`) makes the search index in `rules/index/` and downloads
the free embedding model into `rules/models/`. Both are ignored by git too.
