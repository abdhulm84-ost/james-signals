"""test_d287_gtc_entries.py — the market decides the fill (2026-12-11,
the user: "market dynamics shud decide rather me calling out").

D287: the RUNWAY-class entry orders (the expiry >= 3 sessions) rest GTC
at his number — the pullback fills or the thesis dies; no clock expiry.
The thesis-death guard is the only stop: the mark falls 10%+ past his
number (the D257 correction window) -> the resting entry cancels. The
short-dated keeps the 6h TTL (the session-bounded).

Run: python test_d287_gtc_entries.py   (exit 0 = green)
"""
import datetime
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp                     # noqa: E402
import alpaca_exec                          # noqa: E402

FAILS = []
SENT = []


def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)


jp.us_session_for_today = lambda: datetime.date(2026, 12, 11)
jp.log = lambda m: None
jp.save_state = lambda s: None
jp.push = lambda t, s: None
jp.ledger_row = lambda r: None


class _FE:
    def __init__(self):
        self.cancelled = []
    def cancel(self, oid):
        self.cancelled.append(oid)
        return True, ""
    def close(self, t, limit_price=None, qty=None, tif="day"):
        class R:
            ok, order_id, reason = True, "tpo-1", "s"
        return R()
    def order_fill(self, oid):
        return ("new", None)

fe = _FE()
jp._TRADIER = lambda: fe
jp.spread_mark = lambda t: getattr(fe, "_mark", 5.0)

# (1) the thesis-death guard: the GTC entry with the mark past the window
t = {"id": "TL1", "status": "pending_entry", "tif": "gtc", "entry": 5.0,
     "order_id": "o1", "expiry": "2026-12-18",
     "legs": [[95.0, "put", "sell"], [90.0, "put", "buy"]]}
st = {"open": {"TL1": t}, "closed": {}}
fe._mark = 4.4          # the 12% past his number -> the thesis dead
fe.cancelled.clear()
jp.retry_open_bb(t, st)
check("the GTC entry with the dead thesis cancels",
      t.get("status") == "closed" and fe.cancelled == ["o1"],
      f"status={t.get('status')} cancelled={fe.cancelled}")

# (2) the healthy mark -> the GTC rides (the market decides)
t2 = {"id": "TL2", "status": "pending_entry", "tif": "gtc", "entry": 5.0,
      "order_id": "o2", "expiry": "2026-12-18",
      "legs": [[95.0, "put", "sell"], [90.0, "put", "buy"]]}
st2 = {"open": {"TL2": t2}, "closed": {}}
fe._mark = 5.05        # the market at/above his number -> the ride
fe.cancelled.clear()
jp.retry_open_bb(t2, st2)
check("the healthy GTC entry rides (no clock expiry)",
      t2.get("status") == "pending_entry" and not fe.cancelled,
      f"status={t2.get('status')} cancelled={fe.cancelled}")

# (3) the venue carries the record's TIF
ex = alpaca_exec.AlpacaOptionsExecutor()
ex._call = lambda m, p, b: SENT.append(b) or {"ok": True, "status": 200,
                                              "data": {"id": "x"}}
class _R:
    legs = [type("L", (), {"strike": 95.0, "right": "p", "action": "s",
                           "qty": 1})()]
    expiry = "2026-12-18"
    underlying = "SNDK"
    symbol = "SNDK"
    direction = "short"
    credit = 5.0
    qty = 1
    tif = "gtc"
SENT.clear()
ex.place(_R())
check("the entry order carries time_in_force=gtc",
      SENT and all(b.get("time_in_force") == "gtc" for b in SENT),
      str([b.get("time_in_force") for b in SENT]))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)