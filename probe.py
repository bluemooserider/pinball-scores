"""One-off: check avatar picture format. Prints no names, usernames or links."""
import os
from urllib.parse import urlparse
import requests
from stern_login import TIMEOUT, UA, login
from bridge import api_get

token = login(os.environ["STERN_EMAIL"], os.environ["STERN_PASSWORD"])
m = api_get(token, "user_registered_machines/?group_type=home")
items = (m.get("user") or {}).get("machines", m.get("machines", [])) or []
seen = set()
for it in items:
    mid = str(it.get("id", "")).split(".")[0]
    for e in api_get(token, f"game_machine_high_scores/?machine_id={mid}").get("high_score") or []:
        u = (e.get("user") or {}).get("avatar_url") or ""
        if not u or u in seen: continue
        seen.add(u)
        p = urlparse(u)
        r = requests.get(u, timeout=TIMEOUT, headers={"User-Agent": UA})
        print("avatar", len(seen), "host:", p.netloc, "ext:", os.path.splitext(p.path)[1] or "-",
              "| fetch:", r.status_code, r.headers.get("content-type"), len(r.content), "bytes",
              "| bg set:", bool((e.get("user") or {}).get("background_color_hex")))
print("distinct avatars:", len(seen))
