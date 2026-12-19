"""One-off: check the home-team avatar list. Prints no names, usernames or links."""
import os
from urllib.parse import urlparse
import requests
from stern_login import TIMEOUT, UA, login
from bridge import api_get

TEAMS_BASE = "https://api.prd.sternpinball.io/api/v1/portal"

def shape(x, depth=0, maxd=3):
    if isinstance(x, dict):
        if depth >= maxd: return "{...}"
        return "{" + ", ".join(f"{k}: {shape(v, depth+1, maxd)}" for k, v in x.items()) + "}"
    if isinstance(x, list):
        return f"[{len(x)} x {shape(x[0], depth+1, maxd)}]" if x else "[]"
    return type(x).__name__

token = login(os.environ["STERN_EMAIL"], os.environ["STERN_PASSWORD"])
hdr = {"User-Agent": UA, "Accept": "application/json", "Authorization": f"Bearer {token}",
       "Cookie": f"spb-insider-token={token}", "Referer": "https://insider.sternpinball.com/",
       "Origin": "https://insider.sternpinball.com"}
m = api_get(token, "user_registered_machines/?group_type=home")
items = (m.get("user") or {}).get("machines", m.get("machines", [])) or []
hs_names = set()
for it in items:
    mid = str(it.get("id", "")).split(".")[0]
    for e in api_get(token, f"game_machine_high_scores/?machine_id={mid}").get("high_score") or []:
        n = str((e.get("user") or {}).get("username") or "").lower()
        if n: hs_names.add(n)
        print("score entry: username set", bool(n), "| avatar_url non-empty", bool((e.get("user") or {}).get("avatar_url")))
lids = {(it.get("address") or {}).get("location_id") for it in items} - {None}
print("location ids:", len(lids))
for base in (TEAMS_BASE, "https://cms.prd.sternpinball.io/api/v1/portal"):
    for lid in lids:
        r = requests.get(f"{base}/game_teams/?location_id={lid}", timeout=TIMEOUT, headers=hdr)
        print(urlparse(base).netloc, "game_teams status:", r.status_code)
        if not r.ok: continue
        d = r.json(); print("shape:", shape(d))
        team = d.get("team") if isinstance(d, dict) else d if isinstance(d, list) else None
        if not team: continue
        with_av = [t for t in team if isinstance(t, dict) and t.get("avatar_url")]
        print("team members:", len(team), "| with avatar:", len(with_av),
              "| high-score players on team:", len(hs_names & {str(t.get('username','')).lower() for t in team}))
        for i, t in enumerate(with_av[:3]):
            u = urlparse(t["avatar_url"])
            a = requests.get(t["avatar_url"], timeout=TIMEOUT, headers={"User-Agent": UA})
            print(f"avatar {i+1}: host {u.netloc} ext {os.path.splitext(u.path)[1] or '-'} | {a.status_code} {a.headers.get('content-type')} {len(a.content)} bytes")
        break
