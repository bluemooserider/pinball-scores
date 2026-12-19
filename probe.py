"""One-off: why don't score usernames match team usernames? Prints no names."""
import os, re
import requests
from stern_login import TIMEOUT, UA, login
from bridge import api_get

token = login(os.environ["STERN_EMAIL"], os.environ["STERN_PASSWORD"])
hdr = {"User-Agent": UA, "Accept": "application/json", "Authorization": f"Bearer {token}",
       "Cookie": f"spb-insider-token={token}", "Referer": "https://insider.sternpinball.com/",
       "Origin": "https://insider.sternpinball.com"}
norm = lambda s: re.sub(r"[^a-z0-9]", "", str(s or "").lower())
m = api_get(token, "user_registered_machines/?group_type=home")
me = m.get("user") or {}
print("account user keys:", sorted(k for k in me.keys() if k != "machines"))
my_name = norm(me.get("username"))
items = me.get("machines", m.get("machines", [])) or []
lid = (items[0].get("address") or {}).get("location_id")
team = requests.get(f"https://api.prd.sternpinball.io/api/v1/portal/game_teams/?location_id={lid}",
                    timeout=TIMEOUT, headers=hdr).json().get("team") or []
tn = [norm(t.get("username")) for t in team]
print("team size", len(team), "| account owner on team:", my_name in tn if my_name else "no username on account")
print("team initials-like field present:", any("initials" in t for t in team))
seen = set()
for it in items:
    mid = str(it.get("id", "")).split(".")[0]
    for e in api_get(token, f"game_machine_high_scores/?machine_id={mid}").get("high_score") or []:
        u = e.get("user") or {}
        n = norm(u.get("username"))
        if not n or n in seen: continue
        seen.add(n)
        print(f"score player {len(seen)}: len {len(n)} | is account owner {n == my_name}"
              f" | exact team match {n in tn} | substring of a team name {any(n in t or t in n for t in tn if t)}"
              f" | has initials {bool(u.get('initials'))} | id set {u.get('id') is not None}")
print("team name lengths:", sorted(len(t) for t in tn))
