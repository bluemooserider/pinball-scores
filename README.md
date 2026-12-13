# pinball-scores

Publishes the high scores from my Stern Insider Connected home machines for a Glance LED sign.

Every 30 minutes a GitHub Action (`.github/workflows/scores.yml`):

1. logs into Stern Insider Connected with the `STERN_EMAIL` / `STERN_PASSWORD` repository secrets (`bridge.py`, `stern_login.py`),
2. writes `scores.json` (machine names, player initials and scores only),
3. draws 192x32 PNG images of the scores into `site/` (`render.py`), which Cloudflare Pages publishes for Glance Private Apps.

Stern has no public API; the login follows Stern's own website and may need updating if Stern changes it.
