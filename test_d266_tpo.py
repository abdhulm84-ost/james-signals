"""test_d266_tpo.py — the booking becomes an order, not a hope
(2026-12-09, the user binding HIS rule — msg 4987: "If we take any
Overnight, pl create Limit orders at 20% gains so we dont miss booking
gains". The TL4973/TL4991 class: two exits missed to invisible fills
(~$1,100 paper) where his pre-placed limits booked him automatically).

Run: python test_d266_tpo.py   (exit 0 = green)
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp             # noqa: E402

FAILS = []
def check(name, got, want):
    ok = got == want
    print(f"{'PASS' if ok else 'FAIL'}  {name}  = {got!r}"
          + ("" if ok else f"  want {want!r}"))
    if not ok:
        FAILS.append(name)

CLOSES = []
class _FakeT:
    def close(self, trade, limit_price=None, qty=None, tif="day"):
        CLOSES.append((trade, limit_price, tif))
        class _Ex:
            order_id = "tpo-1"; ok = True; reason = "q"
        return _Ex()
    def cancel(self, oid):
        return (True, None)
jp.log = lambda m: None
jp.save_state = lambda *a, **k: None
jp.ledger_row = lambda *a, **k: None
jp._TRADIER = lambda: _FakeT()

print("D266 — the credit spread buys back at 0.8x (the +20% book)")
t = {"id": "T1", "status": "open_tradier", "entry": 6.10,
     "legs": [[7220, "c", "sell"], [7235, "c", "buy"]],
     "instrument": "SPXW", "direction": "short", "qty": 1}
CLOSES.clear()
jp._place_tpo(t, {"open": {"T1": t}, "closed": {}})
check("the TPO limit is 80% of the credit", CLOSES[0][1], 4.88)
check("the TPO rides GTC (D284)", CLOSES[0][2], "gtc")
check("the row carries the flag", t.get("_tpo"), True)
check("the note names D266", ("D266" in (t.get("fill_note") or "")), True)

print("D266 — the long option sells at 1.2x")
t2 = {"id": "T2", "status": "open_tradier", "entry": 15.45,
      "opt_id": "META 261209C00650000", "instrument": "META",
      "direction": "long", "qty": 1}
CLOSES.clear()
jp._place_tpo(t2, {"open": {"T2": t2}, "closed": {}})
check("the TPO limit is 120% of the entry", CLOSES[0][1], 18.54)

print("D266 — one placement per trade (the guard)")
CLOSES.clear()
jp._place_tpo(t2, {"open": {"T2": t2}, "closed": {}})
check("the second call places nothing", CLOSES, [])

print("D266 — a non-open row is untouched")
t3 = {"id": "T3", "status": "pending", "entry": 5.0}
CLOSES.clear()
jp._place_tpo(t3, {})
check("nothing placed for the resting", CLOSES, [])

print("D267 — the target ladder owns its exits (the runners skip the TPO)")
t4 = {"id": "T4", "status": "open_tradier", "entry": 1.2, "targets": [1.5, 1.9, 2.4],
      "opt_id": "CMCSA 261211C00255000", "instrument": "CMCSA",
      "direction": "long", "qty": 1}
CLOSES.clear()
jp._place_tpo(t4, {"open": {"T4": t4}, "closed": {}})
check("the runner places no TPO", CLOSES, [])
check("the runner keeps its targets", t4.get("targets"), [1.5, 1.9, 2.4])

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
