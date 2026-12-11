"""test_d269_covered_ordering.py — the sell leg never goes out naked
(2026-12-09, the 5011/5013 rejections: "account not eligible to trade
uncovered option contract" — the Alpaca per-leg lane placed the SELL wing
first and the covered-only account rejected every spread; the whole
bread-and-butter class died in one line).

D269's fix: the BUY wing opens first (the defined-risk side).
D290 (2026-12-11): the package now places ATOMICALLY (one mleg order) and
closes atomically too — the covered ordering survives INSIDE the package
(the buy wing is the first leg). The per-leg lane is the FALLBACK (mleg
refused) and keeps the buy-first ordering there as well.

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
SENT = []       # per-leg submissions (the fallback lane)
BODIES = []     # raw POST bodies (both lanes)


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


def _capture(m, p, b=None, data_host=False):
    if b is not None:
        BODIES.append(b)
    return {"ok": True, "status": 200, "data": {"id": "m" + str(len(BODIES))}}


def _fallback(m, p, b=None, data_host=False):
    if b is not None and b.get("order_class") == "mleg":
        return {"ok": False, "status": 422,
                "reason": "order_class mleg not supported"}
    if b is None:                     # the NBBO quote for the fallback legs
        try:
            sym = p.split("symbols=")[1].split("&")[0]
        except Exception:
            sym = "?"
        return {"ok": True, "status": 200,
                "data": {"quotes": {sym: {"bp": 9.0, "ap": 10.0}}}}
    SENT.append(b)
    return {"ok": True, "status": 200, "data": {"id": "o" + str(len(SENT))}}


print("D290/D269 — the package places ATOMICALLY (mleg), buy wing first")
BODIES.clear()
ex._call = _capture
r = ex.place(_R())
check("one atomic mleg order (never per-leg)", len(BODIES), 1)
check("mleg order class", (BODIES[0].get("order_class") if BODIES else None),
      "mleg")
_ml = (BODIES[0].get("legs") or []) if BODIES else []
check("the buy (the long wing) is FIRST in the package",
      (_ml[0]["side"] if _ml else None), "buy")
check("the sell (the covered short) is second",
      (_ml[1]["side"] if _ml else None), "sell")
check("the order reports the package", getattr(r, "ok", None), True)

print("D269 — the per-leg FALLBACK keeps covered ordering (mleg refused)")
SENT.clear()
BODIES.clear()
ex._call = _fallback
r = ex.place(_R())
check("both legs placed", len(SENT), 2)
check("the buy (the long wing) goes FIRST", SENT[0].get("side"), "buy")
check("the sell (the covered short) goes second", SENT[1].get("side"), "sell")
check("the order reports both legs", getattr(r, "ok", None), True)

print("D269 — the bull put spread mirrors it (fallback ordering)")
class _R2(_R):
    legs = [_L(7230, "put", "sell"), _L(7215, "put", "buy")]
SENT.clear()
ex.place(_R2())
check("the put wing buys first too", SENT[0].get("side"), "buy")
check("the put sell is covered second", SENT[1].get("side"), "sell")

print("D290/D269 — the EXIT closes ATOMICALLY too (the cover first)")
BODIES.clear()
ex._call = _capture
_T = {"legs": [[7250.0, "call", "sell"], [7265.0, "call", "buy"]],
      "symbol": "SPXW", "opt_underlying": "SPXW", "expiry": "2026-12-08",
      "direction": "short", "qty": 1}
r = ex.close(_T, limit_price=5.75)
_cl = (BODIES[0].get("legs") or []) if BODIES else []
check("one atomic mleg close",
      len([b for b in BODIES if b.get("order_class") == "mleg"]), 1)
check("the buy-back (the cover) is FIRST", (_cl[0]["side"] if _cl else None),
      "buy")
check("the sell of the long wing is second", (_cl[1]["side"] if _cl else None),
      "sell")
check("the close limit is the debit cap (mleg sign: + = debit)",
      (BODIES[0].get("limit_price") if BODIES else None), "5.75")

print("D269 — the EXIT fallback keeps the ordering too")
SENT.clear()
ex._call = _fallback
r = ex.close(_T, limit_price=5.75)
check("the exit fallback count", len(SENT), 2)
check("the buy-back (the cover) goes first", SENT[0].get("side"), "buy")
check("the sell of the long wing is second", SENT[1].get("side"), "sell")

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
