"""Stern Insider Connected -> scores.json bridge for a Glance LED app.

Logs into Stern Insider Connected with STERN_EMAIL / STERN_PASSWORD
(GitHub secrets), reads the high scores of every home machine on the
account, and writes scores.json: machine names, player initials and
scores only. No usernames, emails, tokens or passwords are written.
"""

import datetime
import json
import os
import re
import sys

import requests

from stern_login import API_BASE, TIMEOUT, UA, login

OUT_FILE = "scores.json"
MAX_SCORES = 5  # Grand Champion + high scores 1-4


def api_get(token: str, path: str):
    r = requests.get(f"{API_BASE}/{path}", timeout=TIMEOUT, headers={
        "User-Agent": UA,
        "Accept": "application/json, text/plain, */*",
        "Referer": "https://insider.sternpinball.com/",
        "Origin": "https://insider.sternpinball.com",
        "Authorization": f"Bearer {token}",
        "Cookie": f"spb-insider-token={token}",
    })
    r.raise_for_status()
    return r.json()


def clean_initials(user: dict) -> str:
    raw = str(user.get("initials") or "").strip().upper()
    raw = re.sub(r"[^A-Z0-9 ]", "", raw)
    return raw[:3] or "???"


def to_int(value) -> int:
    digits = re.sub(r"[^0-9]", "", str(value or ""))
    return int(digits) if digits else 0


def build(machines_data, scores_for) -> dict:
    """Turn Stern's responses into the small scores.json the Glance app reads.

    scores_for(machine_id) returns Stern's high-score response for one machine.
    """
    user = machines_data.get("user") or {}
    items = user.get("machines", machines_data.get("machines", [])) or []
    machines = []
    for item in items:
        mid = str(item.get("id", "")).split(".")[0]
        title = ((item.get("model") or {}).get("title") or {})
        name = str(title.get("name") or "UNKNOWN").strip()
        if not mid:
            continue
        raw = scores_for(mid).get("high_score") or []
        scores = []
        for i, entry in enumerate(raw[:MAX_SCORES]):
            scores.append({
                "label": "GC" if i == 0 else f"#{i}",
                "initials": clean_initials(entry.get("user") or {}),
                "score": to_int(entry.get("score")),
            })
        machines.append({"name": name.upper(), "scores": scores})
    machines.sort(key=lambda m: m["name"])
    return {"version": 1, "machines": machines}


def main() -> int:
    email = os.environ.get("STERN_EMAIL", "").strip()
    password = os.environ.get("STERN_PASSWORD", "")
    if not email or not password:
        print("Set the STERN_EMAIL and STERN_PASSWORD secrets first.", file=sys.stderr)
        return 1

    token = login(email, password)
    data = build(api_get(token, "user_registered_machines/?group_type=home"),
                 lambda mid: api_get(token, f"game_machine_high_scores/?machine_id={mid}"))

    if not data["machines"]:
        print("Logged in, but no home machines are registered on this account.",
              file=sys.stderr)
        return 1

    # Only rewrite the file when the scores changed, so GitHub keeps a clean
    # history: one commit per new high score.
    old = None
    if os.path.exists(OUT_FILE):
        try:
            with open(OUT_FILE) as f:
                old = json.load(f)
        except ValueError:
            pass
    if old and old.get("machines") == data["machines"]:
        print("No new scores.")
        return 0

    data["updated"] = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    with open(OUT_FILE, "w") as f:
        json.dump(data, f, indent=1)
        f.write("\n")
    for m in data["machines"]:
        top = m["scores"][0] if m["scores"] else None
        print(f"{m['name']}: " + (f"GC {top['initials']} {top['score']:,}" if top else "no scores"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
