"""test_d284_tpo_gtc.py — the TPO rides GTC and re-places when dead
(2026-12-11, the morning flag: "the orders are placed but the books
haven't banked" — the take-profits rode DAY orders and died at the bell
while the winners rode on).

D284: his overnight rule ('pl create Limit orders at 20% gains so we
dont miss booking gains') needs the order to SURVIVE the close — the
TPO places as GTC, and a dead order (the DAY-era expiry) clears the
guard and re-places. The booking is an order, not a hope.

Run: python test_d284_tpo_gtc.py   (exit 0 = green)
"""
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


class _FE:
    venue = "alpaca"

    def __init__(self):
        self.orders = []

    def close(self, t, limit_price=None, qty=None, tif="day"):
        self.orders.append((limit_price, tif))

        class R:
            ok, order_id, reason = True, "tpo-1", "s"
        return R()

    def order_fill(self, oid):
        return getattr(self, "_fill", ("open", None))

    def order_quantity(self, o):
        return 1


jp.save_state = lambda s: None
jp.push = lambda t, s: None
jp.ledger_row = lambda r: None
jp.log = lambda m: None
fe = _FE()
jp._TRADIER = lambda: fe

T = {"id": "TL1", "instrument": "SPXW", "status": "open_tradier",
     "direction": "short", "entry": 8.0, "qty": 1,
     "legs": [[7200.0, "call", "sell"], [7220.0, "call", "buy"]],
     "expiry": "2026-12-10"}

# (1) the TPO places as GTC (the overnight persistence)
t = dict(T)
fe.orders.clear()
jp._place_tpo(t, {"open": {"TL1": t}})
check("the TPO places as GTC", fe.orders and fe.orders[0][1] == "gtc",
      str(fe.orders))
check("the TPO price is the +20% line (0.8x the credit)",
      fe.orders and fe.orders[0][0] == 6.4, str(fe.orders))

# (2) a LIVE TPO order -> the guard holds (no re-place)
t2 = dict(T)
fe.orders.clear()
fe._fill = ("open", None)
jp._place_tpo(t2, {"open": {"TL1": t2}})
fe.orders.clear()
jp._place_tpo(t2, {"open": {"TL1": t2}})
check("a live TPO never re-places", not fe.orders, str(fe.orders))

# (3) a DEAD TPO order (the DAY-era expiry) -> the re-place as GTC
t3 = dict(T)
fe._fill = ("expired", None)
fe.orders.clear()
jp._place_tpo(t3, {"open": {"TL1": t3}})
fe.orders.clear()
jp._place_tpo(t3, {"open": {"TL1": t3}})
check("the dead TPO re-places as GTC", fe.orders and fe.orders[0][1] == "gtc",
      str(fe.orders))

# (4) the alpaca transport carries the tif
ex = alpaca_exec.AlpacaOptionsExecutor()
ex._call = lambda m, p, b: SENT.append(b) or {"ok": True, "status": 200,
                                              "data": {"id": "x"}}
ex._submit("SPY", "buy", 1, 5.0, tif="gtc")
check("the venue transport sends time_in_force=gtc",
      SENT and SENT[-1].get("time_in_force") == "gtc", str(SENT[-1:]))
ex._submit("SPY", "buy", 1, 5.0)
check("the default TIF stays day (the exits unchanged)",
      SENT[-1].get("time_in_force") == "day", str(SENT[-1:]))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)