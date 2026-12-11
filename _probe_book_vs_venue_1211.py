# -*- coding: utf-8 -*-
"""_probe_book_vs_venue_1211.py — READ-ONLY full book-vs-venue delta table.

For every state.json trade row: map its order ids to the venue's actual
orders, reconstruct the REAL cash flows + legs actually held, and print the
delta vs the book. This is the restate input for D290. Writes nothing.
"""
import json
import pathlib
import sys
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import alpaca_exec  # noqa: E402

BASE = "https://paper-api.alpaca.markets/v2"
key, sec = alpaca_exec._creds()
H = {"APCA-API-KEY-ID": key or "", "APCA-API-SECRET-KEY": sec or ""}


def get(path):
    req = urllib.request.Request(BASE + path, headers=H)
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read() or b"{}")


orders = {}
for st in ("closed", "open"):
    for o in get(f"/orders?status={st}&limit=200"):
        orders[str(o.get("id"))] = o

st = json.loads(pathlib.Path("state.json").read_text(encoding="utf-8"))
rows = []
for bucket in ("open", "closed"):
    b = st.get(bucket) or {}
    for k, v in b.items():
        if isinstance(v, dict) and (v.get("legs") or v.get("order_id")):
            rows.append((bucket, k, v))

print(f"{'trade':12s} {'bk_entry':>8s} {'real_cr':>8s} {'bk_pnl':>9s} "
      f"{'cash':>8s} {'held_at_exp':>11s} {'delta':>9s}  verdict")
print("-" * 100)
tot_book = tot_real = 0.0
problems = []
for bucket, k, t in sorted(rows, key=lambda r: str(r[2].get("id"))):
    tid = str(t.get("id") or k)
    ids = []
    for f in ("order_id", "tpo_id", "close_order_id"):
        v = str(t.get(f) or "")
        ids += [x.strip() for x in v.split(",") if x.strip()]
    cash = 0.0
    held = {}          # occ-ish key (symbol) -> net qty
    fills, ghosts = [], []
    for oid in ids:
        o = orders.get(oid)
        if not o:
            ghosts.append(oid[:8] + "?")
            continue
        stt = str(o.get("status") or "")
        sym = str(o.get("symbol") or "")
        q = float(o.get("qty") or 0)
        if stt == "filled" and o.get("filled_avg_price") is not None:
            px = float(o.get("filled_avg_price"))
            sgn = -1.0 if str(o.get("side")) == "buy" else 1.0
            cash += sgn * px * 100 * q
            dq = q if str(o.get("side")) == "buy" else -q
            held[sym] = held.get(sym, 0) + dq
            fills.append(f"{oid[:8]}{str(o.get('side'))[:1]}{sym[-9:]}@{px:g}x{q:g}")
        else:
            fills.append(f"{oid[:8]}:{stt}")
    bk_entry = t.get("entry")
    bk_pnl = t.get("pnl")
    # crude true pnl: cash + (expiry intrinsic of held legs) is row-specific;
    # here we print cash-only and flag rows where book != cash story.
    held_s = ",".join(f"{s[-9:]}{v:+g}" for s, v in held.items() if v) or "none"
    tag = ""
    n_legs = len(t.get("legs") or [])
    if n_legs and len([f for f in fills if "@" in f]) < n_legs:
        tag += "PARTIAL "
    if any("expired" in f or "canceled" in f for f in fills) and n_legs:
        tag += "UNFILLED-LEG "
    if bucket == "open" and t.get("status") == "close_pending":
        tag += "STUCK "
    if bk_pnl is None and bucket == "closed":
        tag += "UNSETTLED "
    if tag:
        problems.append((tid, tag.strip(), held_s, cash, bk_entry, bk_pnl, " | ".join(fills)))
    print(f"{tid:12s} {str(bk_entry):>8s} {'':>8s} {str(bk_pnl):>9s} "
          f"{cash:8.0f} {held_s:>11s} {'':>9s}  {tag}")

print()
print("=" * 30, "PROBLEM ROWS", "=" * 30)
for tid, tag, held_s, cash, bk_entry, bk_pnl, fills in problems:
    print(f"\n{tid}  [{tag}]  book_entry={bk_entry} book_pnl={bk_pnl}")
    print(f"  venue cash={cash:+.0f}  held={held_s}")
    print(f"  fills: {fills}")

print(f"\nVENUE ORDERS INDEXED: {len(orders)}")
print("PROBE DONE (read-only)")
