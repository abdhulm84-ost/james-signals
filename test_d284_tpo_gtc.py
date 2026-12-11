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

# (5) D285/D305: the close's net cap — the ATOMIC close (D290, 2026-12-11)
# carries it as the PACKAGE limit (mleg sign: + = debit = what we pay to
# close); the per-leg FALLBACK keeps D285: the cap rides the BUY-to-close
# wing only, the SELL-to-close wing rides the market (a shared net limit
# never fills — the TPO case).
def _cap(m, pth, b=None, data_host=False):
    if b is not None:
        SENT.append(b)
    return {"ok": True, "status": 200, "data": {"id": "x"}}


def _nomleg(m, pth, b=None, data_host=False):
    if b is not None and b.get("order_class") == "mleg":
        return {"ok": False, "status": 422, "reason": "mleg not supported"}
    if b is not None:
        SENT.append(b)
    return {"ok": True, "status": 200, "data": {"id": "x"}}


_T = {"legs": [[95.0, "put", "sell"], [90.0, "put", "buy"]],
      "symbol": "SNDK", "opt_underlying": "SNDK", "expiry": "2026-12-18",
      "direction": "short", "qty": 3}
ex._call = _cap
SENT.clear()
ex.close(dict(_T), limit_price=5.36, tif="gtc")
_m = SENT[-1] if SENT else {}
check("the ATOMIC close carries the net cap as the package limit",
      _m.get("order_class") == "mleg" and _m.get("limit_price") == "5.36"
      and _m.get("time_in_force") == "gtc", str(_m))

ex._call = _nomleg
SENT.clear()
ex.close(dict(_T), limit_price=5.36, tif="gtc")
by_side = {b.get("side"): b for b in SENT}
check("fallback: the buy-to-close wing carries the net cap",
      by_side.get("buy", {}).get("limit_price") == "5.36",
      str(by_side.get("buy")))
check("fallback: the sell-to-close wing rides the market (D285)",
      "limit_price" not in by_side.get("sell", {}),
      str(by_side.get("sell")))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)