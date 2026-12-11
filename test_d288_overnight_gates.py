"""test_d288_overnight_gates.py — the overnight-shut gates (2026-12-11,
the user's "no silly errors" bar).

D288: the post-bell rows showed two loops that burned the night:
1. the close-FAILED storm (TL5115) — an expired 0DTE kept re-firing the
   close into the venue's PM-settled refusal ("orders for PM-settled index
   options cannot be placed after market close on expiration") every ~90s
   because the fail paths never armed the D201 backoff;
2. the TPO re-place loop (TL5101) — the stuck-check treats an unfilled
   overnight GTC as stuck and cancel/re-places every ~10 min.

Rules:
- every close-fail arms the D201 backoff (30 min);
- an expired-today contract AFTER the bell routes to expiry settlement
  (never a close retry — the venue refusal is terminal);
- settle_expired takes a same-day expiry once the session is over;
- the TPO stuck-check only fires while the tape runs; re-places are capped.

Run: python test_d288_overnight_gates.py   (exit 0 = green)
"""
import datetime
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp                     # noqa: E402

FAILS = []


def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)


jp.log = lambda m: None
jp.save_state = lambda s: None
jp.push = lambda t, s: None
jp.ledger_row = lambda r: None
jp._lc_finish = lambda *a, **k: None
jp.market_open_now = lambda: False          # the overnight default
jp._session_closed_now = lambda: True
jp.us_today = lambda: datetime.date(2026, 12, 10)


class _FE:
    venue = "alpaca"

    def __init__(self):
        self.orders = []
        self.cancelled = []
        self._fill = ("new", None)
        self.close_reason = ""
        self.close_ok = True

    def close(self, t, limit_price=None, qty=None, tif="day"):
        self.orders.append((limit_price, tif))

        class R:
            ok, order_id, reason = True, "tpo-1", "s"
        if not self.close_ok:

            class R2:
                ok, order_id = False, None
                reason = self.close_reason or (
                    "orders for PM-settled index options cannot be placed "
                    "after market close on expiration")
            return R2()
        return R()

    def cancel(self, oid):
        self.cancelled.append(oid)
        return True, ""

    def order_fill(self, oid):
        return getattr(self, "_fill", ("new", None))

    def order_quantity(self, o):
        return 1


fe = _FE()
jp._TRADIER = lambda: fe
jp._venue_exec = lambda t: fe
jp._anchor_spot = lambda *a, **k: None
jp.spread_mark = lambda t: getattr(fe, "_mark", 5.0)
jp.opt_mark = lambda t: getattr(fe, "_mark", 5.0)


def _trade(**kw):
    t = {"id": "TL1", "status": "open_tradier", "executor": "tradier",
         "instrument": "SPXW", "symbol": "SPXW",
         "direction": "short", "entry": 8.0, "qty": 1,
         "legs": [[7200.0, "call", "sell"], [7220.0, "call", "buy"]],
         "expiry": "2026-12-10"}
    t.update(kw)
    return t


# ------------------------------------------------ (1) fail arms the backoff
t = _trade()
st = {"open": {"TL1": t}, "closed": {}}
fe.close_ok = False
fe.close_reason = ("orders for PM-settled index options cannot be placed "
                   "after market close on expiration")
jp.market_open_now = lambda: True
ex = jp._venue_exec(t).close(t, limit_price=5.0)
assert not ex.ok
jp._close_fail_guard(t, ex.reason)
check("a close-fail arms the D201 backoff", bool(t.get("_close_retry_at")),
      str(t.get("_close_retry_at")))
check("the PM-settled refusal class is terminal (_close_dead)",
      t.get("_close_dead") is True, str(t.get("_close_dead")))

t2 = _trade(id="TL2", expiry="2026-12-18")
jp._close_fail_guard(t2, "market is closed")
check("a transient 'market is closed' refusal is NOT terminal",
      not t2.get("_close_dead") and bool(t2.get("_close_retry_at")),
      f"dead={t2.get('_close_dead')} retry={t2.get('_close_retry_at')}")

# ------------------------------------------------ (2) expired post-bell gate
t3 = _trade(id="TL3")
st3 = {"open": {"TL3": t3}, "closed": {}}
fe.orders.clear()
fe.close_ok = True
jp.market_open_now = lambda: False         # after the bell
fe._mark = 1.2
jp.close_trade(t3, 1.2, "stop hit", st3)
check("an expired post-bell contract never sends a close order",
      not fe.orders, str(fe.orders))
check("it routes to expiry settlement (_close_dead)",
      t3.get("_close_dead") is True, str(t3.get("_close_dead")))
check("the routing note is stamped once (D288)",
      "D288" in str(t3.get("fill_note") or ""), str(t3.get("fill_note")))

# same call again -> note is not duplicated
n_notes = str(t3.get("fill_note")).count("D288")
jp.close_trade(t3, 1.2, "stop hit", st3)
check("the routing note does not duplicate on the next cycle",
      str(t3.get("fill_note")).count("D288") == n_notes,
      f"count={str(t3.get('fill_note')).count('D288')}")

# a LIVE (12/18) contract after the bell keeps the normal close path
t4 = _trade(id="TL4", expiry="2026-12-18")
st4 = {"open": {"TL4": t4}, "closed": {}}
fe.orders.clear()
fe.close_ok = True
jp.close_trade(t4, 5.0, "stop hit", st4)
check("a live 12/18 contract still sends its close (only expiries gate)",
      bool(fe.orders) and not t4.get("_close_dead"),
      f"orders={fe.orders} dead={t4.get('_close_dead')}")

# ------------------------------------------------ (3) settle same-day expiry
jp._positions_now = lambda: {}
jp._expiry_close = lambda sym, day: 7075.0
t5 = _trade(id="TL5", entry=1.35,
            legs=[[7075.0, "call", "sell"], [7075.0, "put", "sell"],
                  [7085.0, "call", "buy"], [7065.0, "put", "buy"]])
st5 = {"open": {"TL5": t5}, "closed": {}}
jp._session_closed_now = lambda: True      # after the bell on expiry day
jp.settle_expired(st5)
check("a same-day expiry settles once the session is over",
      t5.get("status") == "closed" and "expired" in str(t5.get("fill_note")),
      f"status={t5.get('status')} note={t5.get('fill_note')}")
check("the settle books vs the official close",
      t5.get("exit_price") == 7075.0, str(t5.get("exit_price")))

# pre-bell the same row must NOT settle (the day's closes come first)
t6 = _trade(id="TL6", entry=8.0)
st6 = {"open": {"TL6": t6}, "closed": {}}
jp._session_closed_now = lambda: False     # in-session
jp.market_open_now = lambda: True
jp.settle_expired(st6)
check("a same-day expiry does not settle while the session runs",
      t6.get("status") == "open_tradier", str(t6.get("status")))

# ------------------------------------------------ (4) TPO: overnight rest
jp._session_closed_now = lambda: True
jp.market_open_now = lambda: False         # overnight
t7 = _trade(id="TL7", expiry="2026-12-18", entry=6.70,
            legs=[[95.0, "put", "sell"], [90.0, "put", "buy"]])
st7 = {"open": {"TL7": t7}, "closed": {}}
fe._fill = ("new", None)
fe.orders.clear()
fe.cancelled.clear()
fe._mark = 5.0                              # mark through the TPO line
jp._place_tpo(t7, st7)                      # first placement
assert fe.orders, "setup: the TPO must place"
t7["tpo_at"] = time.time() - 700            # age past the 600s stuck window
fe.orders.clear()
jp._place_tpo(t7, st7)
check("an unfilled overnight GTC is a HEALTHY rest (no re-place)",
      not fe.orders and not fe.cancelled,
      f"orders={fe.orders} cancelled={fe.cancelled}")

# in-session the same signature is the stuck form -> re-place
jp.market_open_now = lambda: True
fe.orders.clear()
fe.cancelled.clear()
jp._place_tpo(t7, st7)
check("in-session the stuck signature still re-places (D284 kept)",
      fe.orders and fe.cancelled == [t7.get("tpo_id")],
      f"orders={fe.orders} cancelled={fe.cancelled}")
check("the re-place is counted toward the cap",
      int(t7.get("_tpo_replaces") or 0) == 1, str(t7.get("_tpo_replaces")))

# ------------------------------------------------ (5) the re-place cap
t7["_tpo"] = True
t7["_tpo_replaces"] = 3
t7["tpo_id"] = "old-1"
fe._fill = ("expired", None)
fe.orders.clear()
fe.cancelled.clear()
jp._place_tpo(t7, st7)
check("the dead-order re-place stops at the cap",
      t7.get("_tpo_retired") is True and not fe.orders,
      f"retired={t7.get('_tpo_retired')} orders={fe.orders}")

# ------------------------------------------------ (6) refused TPO place
fe._fill = ("new", None)
fe.close_ok = False
fe.close_reason = ("orders for PM-settled index options cannot be placed "
                   "after market close on expiration")
t8 = _trade(id="TL8", expiry="2026-12-10", entry=1.35,
            legs=[[7075.0, "call", "sell"], [7085.0, "call", "buy"]])
st8 = {"open": {"TL8": t8}, "closed": {}}
fe.orders.clear()
jp.market_open_now = lambda: False
jp._place_tpo(t8, st8)
check("a refused TPO place is never marked 'resting'",
      not t8.get("_tpo") and not t8.get("tpo_id"),
      f"_tpo={t8.get('_tpo')} tpo_id={t8.get('tpo_id')}")
check("the PM-settled refusal marks the row dead",
      t8.get("_close_dead") is True, str(t8.get("_close_dead")))
check("the refused place backs off instead of looping",
      bool(t8.get("_tpo_retry_at")), str(t8.get("_tpo_retry_at")))
fe.close_ok = True
fe.orders.clear()
jp._place_tpo(t8, st8)                       # within the backoff window
check("the backoff window holds (no re-attempt inside it)",
      not fe.orders, str(fe.orders))

# ------------------------------------------------ (7) settle vs broker-view
# failure: the venue-proven dead rows settle anyway; ordinary rows wait.
jp._positions_now = lambda: None               # the broker view fails
t9 = _trade(id="TL9", entry=1.35, _close_dead=True,
            legs=[[7075.0, "call", "sell"], [7085.0, "call", "buy"]])
st9 = {"open": {"TL9": t9}, "closed": {}}
jp._session_closed_now = lambda: True
jp._expiry_close = lambda sym, day: 7046.57
jp.settle_expired(st9)
check("a dead row settles even when the broker view fails",
      t9.get("status") == "closed" and "expired" in str(t9.get("fill_note")),
      f"status={t9.get('status')}")

t10 = _trade(id="TL10", entry=1.35, expiry="2026-12-09",
             legs=[[7075.0, "call", "sell"], [7085.0, "call", "buy"]])
st10 = {"open": {"TL10": t10}, "closed": {}}
jp.settle_expired(st10)
check("a PAST-DTE row settles despite the broker-view failure (D311: never strand)",
      t10.get("status") == "closed" and "expired" in str(t10.get("fill_note")),
      f"status={t10.get('status')}")

jp._session_closed_now = lambda: False          # in-session
t11 = _trade(id="TL11", entry=1.35, expiry="2026-12-10",
             legs=[[7075.0, "call", "sell"], [7085.0, "call", "buy"]])
st11 = {"open": {"TL11": t11}, "closed": {}}
jp.settle_expired(st11)
check("a same-day row still waits (the pre-bell guard — no premature settle)",
      t11.get("status") == "open_tradier", str(t11.get("status")))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
