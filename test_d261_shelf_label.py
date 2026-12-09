"""test_d261_shelf_label.py — the thin-cushion park labels the shelf class
(2026-12-08, the RUT 2750/2740 miss: his reversal-from-the-shelf entry
won +$15,500 at 25 lots while our gate parked the mirror; the same-hour
IWM twin lost — the class is genuinely mixed).

Per the user's graduation rule ("initially we will score then good
outcome then it will move into stack for trade"): the park stays, but
the reason LABEls the score-lane class (the short at/near the put wall
or the king node) so the counterfactual buckets it for the Wednesday
promote decision.

Run: python test_d261_shelf_label.py   (exit 0 = green)
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp             # noqa: E402
import terrashade_feed as ts        # noqa: E402

FAILS = []
def check(name, got, want):
    ok = got == want
    print(f"{'PASS' if ok else 'FAIL'}  {name}  = {got!r}"
          + ("" if ok else f"  want {want!r}"))
    if not ok:
        FAILS.append(name)

PARKS = []
class _FakeT:
    def place(self, rec):
        class _Ex:
            order_id = "1"; ok = True; reason = "q"
        return _Ex()
    def cancel(self, oid):
        return (True, None)
jp.log = lambda m: None
jp.save_state = lambda *a, **k: None
jp.push = lambda *a, **k: None
jp.ledger_row = lambda *a, **k: None
jp.park_signal = lambda norm, mid, text, reason, **k: PARKS.append(reason)
jp.market_open_now = lambda: False
jp._session_closed_now = lambda: False
jp._TRADIER = lambda: _FakeT()
jp.opt_quote = lambda *a, **k: 4.95

RUT_NORM = {"instrument": "RUT", "direction": "long", "confidence": 40,
            "horizon": "intraday", "entry": 6.2, "targets": [], "stop": None,
            "spread": {"legs": [
                {"strike": 2750, "right": "p", "action": "sell", "qty": 1},
                {"strike": 2765, "right": "p", "action": "buy", "qty": 1}]}}
# D276 (2026-12-10): the park now lives on the UNVERIFIED class only (the
# user: "it shud only park if predicts are going after verifyig with UW").
# The fixture keeps the low score so the park contract (the D261 shelf
# label) stays testable; the verified class carves out (test_d276).
TEXT = "RuT sell 2750p n buy 2740p n collect $620 for today"

print("D261 — the shelf class labels the park (the score-lane)")
ts._CACHE.clear()
ts._get = lambda *a, **k: {"symbol": "RUT", "spot": 2739.45,
                           "put_wall": 2750.0, "king": 2700.0}
jp._under_quote = lambda u, *a, **k: 2739.45
PARKS.clear()
jp.open_multileg_tradier(dict(RUT_NORM), TEXT, "T1", {"open": {}, "closed": {}})
check("the trade parked (the thin cushion)", len(PARKS), 1)
if PARKS:
    check("the reason names the shelf class",
          ("SHELF-PUT_WALL" in PARKS[0] and "score-lane class (D261)" in PARKS[0]),
          True)

print("D261 — a plain thin cushion keeps the old shape (no shelf)")
ts._CACHE.clear()
ts._get = lambda *a, **k: {"symbol": "RUT", "spot": 2739.45,
                           "put_wall": 2600.0, "king": 2650.0}
PARKS.clear()
jp.open_multileg_tradier(dict(RUT_NORM), TEXT, "T2", {"open": {}, "closed": {}})
check("the park happens", len(PARKS), 1)
if PARKS:
    check("no shelf tag on the plain park",
          ("SHELF" not in PARKS[0] and PARKS[0].endswith("thin cushion, parked")
           or "SHELF" not in PARKS[0]), True)

print("D261 — the king node counts as the shelf too")
ts._CACHE.clear()
ts._get = lambda *a, **k: {"symbol": "RUT", "spot": 2739.45,
                           "put_wall": 2600.0, "king": 2750.0}
PARKS.clear()
jp.open_multileg_tradier(dict(RUT_NORM), TEXT, "T3", {"open": {}, "closed": {}})
if PARKS:
    check("the king shelf is labeled", ("SHELF-KING" in PARKS[0]), True)

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
