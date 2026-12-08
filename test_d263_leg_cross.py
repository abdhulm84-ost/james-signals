"""test_d263_leg_cross.py — the text pair is authoritative
(2026-12-09, the TL5005 mix: the row carried the sell 7240P + the buy
7215P while msg 5005 said the 7240/7230 — the parsed legs leaked across
adjacent messages; the crossed structure settled +$950 by LUCK).

Run: python test_d263_leg_cross.py   (exit 0 = green)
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

PLACED = []
class _FakeT:
    def place(self, rec):
        PLACED.append(rec)
        class _Ex:
            order_id = "1"; ok = True; reason = "q"
        return _Ex()
    def cancel(self, oid):
        return (True, None)
jp.log = lambda m: None
jp.save_state = lambda *a, **k: None
jp.push = lambda *a, **k: None
jp.ledger_row = lambda *a, **k: None
jp.park_signal = lambda *a, **k: None
jp.market_open_now = lambda: False
jp._session_closed_now = lambda: False
jp._TRADIER = lambda: _FakeT()
jp._under_quote = lambda u, *a, **k: 7249.41
jp.opt_quote = lambda *a, **k: 4.5

NORM = {"instrument": "SPX500", "direction": "long", "confidence": 80,
        "horizon": "intraday", "entry": 4.75, "targets": [], "stop": None,
        "spread": {"legs": [
            {"strike": 7240, "right": "p", "action": "sell", "qty": 1},
            {"strike": 7215, "right": "p", "action": "buy", "qty": 1}]}}
TEXT = "Sell SPX 7240P n Buy 7230P n collect $475 for today"

print("D263 — the crossed legs snap to the text pair")
PLACED.clear()
jp.open_multileg_tradier(dict(NORM), TEXT, "T1", {"open": {}, "closed": {}})
check("an order placed", len(PLACED) >= 1, True)
if PLACED:
    legs = [(float(l.strike), str(l.right)[:1], str(l.action)[:1])
            for l in (PLACED[0].legs or [])]
    check("the legs are the TEXT's pair (the 7240 sell + the 7230 buy)",
          sorted(legs), sorted([(7240.0, "p", "s"), (7230.0, "p", "b")]))

print("D263 — a matching pair changes nothing")
NORM2 = {"instrument": "SPX500", "direction": "long", "confidence": 80,
         "horizon": "intraday", "entry": 4.75, "targets": [], "stop": None,
         "spread": {"legs": [
             {"strike": 7240, "right": "p", "action": "sell", "qty": 1},
             {"strike": 7230, "right": "p", "action": "buy", "qty": 1}]}}
PLACED.clear()
jp.open_multileg_tradier(dict(NORM2), TEXT, "T2", {"open": {}, "closed": {}})
if PLACED:
    legs = sorted((float(l.strike), str(l.right)[:1], str(l.action)[:1])
                  for l in (PLACED[0].legs or []))
    check("the legs stay the parsed pair", legs,
          sorted([(7230.0, "p", "b"), (7240.0, "p", "s")]))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
