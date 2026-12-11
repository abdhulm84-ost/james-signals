# -*- coding: utf-8 -*-
"""_probe_venue_truth_1211.py — READ-ONLY broker truth pull for the 12-11
restate (D290). GET-only: positions + orders. Writes nothing, places nothing.
"""
import datetime
import json
import pathlib
import sys
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import alpaca_exec  # noqa: E402  (creds loader only)

BASE = "https://paper-api.alpaca.markets/v2"
key, sec = alpaca_exec._creds()
H = {"APCA-API-KEY-ID": key or "", "APCA-API-SECRET-KEY": sec or ""}


def get(path):
    req = urllib.request.Request(BASE + path, headers=H)
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read() or b"{}")


pos = get("/positions")
print(f"=== POSITIONS ({len(pos)}) ===")
for p in pos:
    print(f"{p.get('symbol'):28s} qty={p.get('qty'):>5s} side={p.get('side'):6s} "
          f"avg={p.get('avg_entry_price'):>8s} now={p.get('current_price'):>8s} "
          f"mktval={p.get('market_value'):>10s} unreal={p.get('unrealized_pl'):>10s}")

orders = get("/orders?status=open&limit=100")
print(f"\n=== OPEN ORDERS ({len(orders)}) ===")
for o in orders:
    print(f"{o.get('symbol'):28s} {o.get('side'):4s} qty={o.get('qty')} "
          f"lim={o.get('limit_price')} tif={o.get('time_in_force')} "
          f"status={o.get('status')} id={str(o.get('id'))[:8]}")

after = (datetime.datetime.now(datetime.timezone.utc)
         - datetime.timedelta(days=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
closed = get(f"/orders?status=closed&limit=200&after={after}")
print(f"\n=== CLOSED/RECENT ORDERS ({len(closed)}) ===")
for o in sorted(closed, key=lambda x: str(x.get("submitted_at"))):
    sym = str(o.get("symbol") or "")
    if o.get("asset_class") == "us_option" or any(c.isdigit() for c in sym):
        print(f"{str(o.get('submitted_at'))[:19]:20s} {sym:28s} {o.get('side'):4s} "
              f"qty={o.get('qty')} avg={o.get('filled_avg_price')} "
              f"lim={o.get('limit_price')} st={o.get('status'):10s} "
              f"filled={o.get('filled_at') and str(o.get('filled_at'))[:19]} "
              f"id={str(o.get('id'))[:8]} legs={len(o.get('legs') or [])}")
print("\nPROBE DONE (read-only)")
