"""test_d269_covered_ordering.py — the sell leg never goes out naked
(2026-12-09, the 5011/5013 rejections: "account not eligible to trade
uncovered option contract" — the Alpaca per-leg lane placed the SELL wing
first and the covered-only account rejected every spread; the whole
bread-and-butter class died in one line).

The fix: the BUY wing opens first (the defined-risk side) — the venue
sees a COVERED short, and a partial-fill race leaves us long the wing,
never naked. The atomic combo order is the Wednesday enhancement.

Run: python test_d269_covered_ordering.py   (exit 0 = green)
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import alpaca_exec                   # noqa: E402

FAILS = []
def check(name, got, want):
    ok = got == want
    print(f"{'PASS' if ok else 'FAIL'}  {name}  = {got!r}"
          + ("" if ok else f"  want {want!r}"))
    if not ok:
        FAILS.append(name)

ex = alpaca_exec.AlpacaOptionsExecutor()
SENT = []
ex._submit = lambda sym, side, qty, limit=None, tif="day": (
    SENT.append((sym, side)) or
    {"ok": True, "status": 200, "data": {"id": "o" + str(len(SENT))}})

class _L:
    def __init__(self, strike, right, action, qty=1):
        self.strike, self.right, self.action, self.qty = (
            strike, right, action, qty)

class _R:
    legs = [_L(7250, "call", "sell"), _L(7265, "call", "buy")]
    expiry = "2026-12-08"
    underlying = "SPXW"
    symbol = "SPXW"
    direction = "short"
    credit = 9.85
    qty = 1

print("D269 — the bear-call spread places the BUY wing first")
SENT.clear()
r = ex.place(_R())
check("both legs placed", len(SENT), 2)
check("the buy (the long wing) goes FIRST", SENT[0][1], "buy")
check("the sell (the covered short) goes second", SENT[1][1], "sell")
check("the order reports both legs", getattr(r, "ok", None), True)

print("D269 — the bull put spread mirrors it")
class _R2(_R):
    legs = [_L(7230, "put", "sell"), _L(7215, "put", "buy")]
SENT.clear()
ex.place(_R2())
check("the put wing buys first too", SENT[0][1], "buy")
check("the put sell is covered second", SENT[1][1], "sell")

print("D269 — the EXIT side buys back the short wing first too")
SENT.clear()
_T = {"legs": [[7250.0, "call", "sell"], [7265.0, "call", "buy"]],
      "symbol": "SPXW", "opt_underlying": "SPXW", "expiry": "2026-12-08",
      "direction": "short", "qty": 1}
ex.close(_T, limit_price=5.75)
check("the exit order count", len(SENT), 2)
check("the buy-back (the cover) goes first", SENT[0][1], "buy")
check("the sell of the long wing is second", SENT[1][1], "sell")

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
