"""One-off: print the SHAPE of Stern's data (field names, types, counts)
so avatars can be added. Prints no names, usernames, links or other values."""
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
m = api_get(token, "user_registered_machines/?group_type=home")
items = (m.get("user") or {}).get("machines", m.get("machines", [])) or []
print("machines:", len(items))
it = items[0]
print("machine item keys:", sorted(it.keys()))
for k in ("location", "location_id", "address"):
    if k in it: print(f"  {k}:", shape(it[k], maxd=2))
mid = str(it.get("id", "")).split(".")[0]
hs = api_get(token, f"game_machine_high_scores/?machine_id={mid}").get("high_score") or []
print("high score entry:", shape(hs[0], maxd=3) if hs else "none")
print("entries with user.username:", sum(1 for e in hs if (e.get("user") or {}).get("username")), "of", len(hs))
loc = it.get("location") or {}
lid = it.get("location_id") or (loc.get("id") if isinstance(loc, dict) else loc)
print("location id found:", bool(lid))
if lid:
    r = requests.get(f"{TEAMS_BASE}/game_teams/?location_id={lid}", timeout=TIMEOUT, headers={
        "User-Agent": UA, "Accept": "application/json", "Authorization": f"Bearer {token}",
        "Cookie": f"spb-insider-token={token}", "Referer": "https://insider.sternpinball.com/",
        "Origin": "https://insider.sternpinball.com"})
    print("game_teams status:", r.status_code)
    if r.ok:
        d = r.json()
        print("game_teams shape:", shape(d, maxd=3))
        team = d.get("team") if isinstance(d, dict) else None
        if team:
            with_av = [t for t in team if t.get("avatar_url")]
            print("team members:", len(team), "with avatar_url:", len(with_av))
            if with_av:
                u = urlparse(with_av[0]["avatar_url"])
                print("avatar host:", u.netloc, "ext:", os.path.splitext(u.path)[1])
                a = requests.get(with_av[0]["avatar_url"], timeout=TIMEOUT, headers={"User-Agent": UA})
                print("avatar fetch:", a.status_code, a.headers.get("content-type"), len(a.content), "bytes")
            names_hs = {(e.get("user") or {}).get("username", "").lower() for e in hs}
            names_tm = {str(t.get("username", "")).lower() for t in team}
            print("high-score players matched to team:", len((names_hs & names_tm) - {""}))
