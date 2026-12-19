"""Stern Insider Connected -> scores.json bridge for a Glance LED app.

Logs into Stern Insider Connected with STERN_EMAIL / STERN_PASSWORD
(GitHub secrets), reads the high scores of every home machine on the
account, and writes scores.json: machine names, player initials and
scores only. No usernames, emails, tokens or passwords are written.

Avatars: the AVATAR_MAP secret pairs initials with home-team usernames,
e.g. "MEN=Mentara,BM=Blue-Moose". For each pair found on the home team,
the teammate's Stern avatar is saved as avatars/<INITIALS>.png (a small
round badge). Usernames are only used for matching and never written.
"""

import datetime
import io
import json
import os
import re
import sys

import requests
from PIL import Image, ImageDraw

from stern_login import API_BASE, TIMEOUT, UA, login

OUT_FILE = "scores.json"
MAX_SCORES = 5  # Grand Champion + high scores 1-4
AVATAR_DIR = "avatars"
AVATAR_SIZE = 13  # pixels on the sign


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


def norm(name) -> str:
    return re.sub(r"[^a-z0-9]", "", str(name or "").lower())


def avatar_pairs() -> dict:
    """AVATAR_MAP secret -> {INITIALS: normalised username}."""
    pairs = {}
    for part in os.environ.get("AVATAR_MAP", "").split(","):
        if "=" in part:
            ini, user = part.split("=", 1)
            ini = re.sub(r"[^A-Z0-9]", "", ini.upper())[:3]
            if ini and norm(user):
                pairs[ini] = norm(user)
    return pairs


def hex_color(value, default=(90, 90, 110)):
    h = re.sub(r"[^0-9a-fA-F]", "", str(value or ""))
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) != 6:
        return default
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def badge(pic: Image.Image, bg) -> Image.Image:
    """Avatar on a circle of the player's colour, shrunk to AVATAR_SIZE."""
    big = AVATAR_SIZE * 8
    circle = Image.new("L", (big, big), 0)
    ImageDraw.Draw(circle).ellipse((0, 0, big - 1, big - 1), fill=255)
    out = Image.new("RGBA", (big, big), bg + (255,))
    pic = pic.convert("RGBA")
    pic.thumbnail((big, big), Image.LANCZOS)
    out.alpha_composite(pic, ((big - pic.width) // 2, (big - pic.height) // 2))
    out.putalpha(circle)
    return out.resize((AVATAR_SIZE, AVATAR_SIZE), Image.LANCZOS)


def update_avatars(token: str, machines_data) -> None:
    pairs = avatar_pairs()
    if not pairs:
        return
    user = machines_data.get("user") or {}
    items = user.get("machines", machines_data.get("machines", [])) or []
    team = {}
    for lid in {(it.get("address") or {}).get("location_id") for it in items} - {None}:
        try:
            for t in api_get(token, f"game_teams/?location_id={lid}").get("team") or []:
                team[norm(t.get("username"))] = t
        except requests.RequestException:
            pass
    os.makedirs(AVATAR_DIR, exist_ok=True)
    found = 0
    for ini, uname in pairs.items():
        t = team.get(uname)
        if not t or not t.get("avatar_url"):
            continue
        try:
            r = requests.get(t["avatar_url"], timeout=TIMEOUT, headers={"User-Agent": UA})
            r.raise_for_status()
            pic = Image.open(io.BytesIO(r.content))
        except (requests.RequestException, OSError):
            continue
        badge(pic, hex_color(t.get("background_color"))).save(
            os.path.join(AVATAR_DIR, f"{ini}.png"), optimize=True)
        found += 1
    print(f"Avatars: {found} of {len(pairs)} listed teammates found on the home team.")


def main() -> int:
    email = os.environ.get("STERN_EMAIL", "").strip()
    password = os.environ.get("STERN_PASSWORD", "")
    if not email or not password:
        print("Set the STERN_EMAIL and STERN_PASSWORD secrets first.", file=sys.stderr)
        return 1

    token = login(email, password)
    machines_data = api_get(token, "user_registered_machines/?group_type=home")
    data = build(machines_data,
                 lambda mid: api_get(token, f"game_machine_high_scores/?machine_id={mid}"))
    update_avatars(token, machines_data)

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
