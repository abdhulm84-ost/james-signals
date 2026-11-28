"""test_d173_close_fill.py — a cancel must not lose a fill (D173).

TL4696 (2026-11-27): the D137 refresh saw the close pending, the cancel
returned OK — but order 42130565 had FILLED @14.2 (the sandbox accepted a
cancel against a just-filled order). The fill was lost, the id popped, and the
loop re-closed a FLAT position all day (every retry wrong-sided, venue
rejects). The refresh now re-verifies the fill AFTER the cancel and never pops
the id without a terminal confirmation from the venue.

Run: python test_d173_close_fill.py   (exit 0 = green)
"""
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp          # noqa: E402

FAILS = []


def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)


CLOSED, PUSHES, ROWS, REPRICED = [], [], [], []
jp.save_state = lambda st: None
jp.push = lambda t, s: PUSHES.append(t)
jp.ledger_row = lambda r: ROWS.append(r)
jp.close_trade = lambda t, px, reason, st: REPRICED.append((t["id"], reason))
jp._lc_finish = lambda *a, **k: None
jp.time.sleep = lambda s: None

STATE = {"canceled": False, "mode": "race"}


def _status(oid):
    # mode "race": pending -> (cancel called) -> filled (the TL4696 race)
    # mode "unconfirmed": always pending (the cancel claimed OK, venue silent)
    # mode "canceled": pending -> canceled (the normal reprice path)
    if STATE["mode"] == "race":
        return ("filled", 14.2) if STATE["canceled"] else ("pending", None)
    if STATE["mode"] == "unconfirmed":
        return "pending", None
    return ("canceled", None) if STATE["canceled"] else ("pending", None)


class _T:
    venue = "tradier"

    def cancel(self, oid):
        STATE["canceled"] = True
        return True, ""


jp._tradier_close_status = _status
jp._TRADIER = lambda: _T()


def _st():
    t = {"id": "TLX", "instrument": "SPXW", "symbol": "SPXW",
         "status": "close_pending", "executor": "tradier", "direction": "short",
         "qty": 1, "entry": 25.7, "expiry": "2026-11-27", "stop": 35.98,
         "targets": [], "close_order_id": "42130565",
         "lim_at": time.time() - 90, "lim_refresh": 0, "_fast_close": True,
         "legs": [[7225.0, "call", "sell"], [7260.0, "call", "buy"]]}
    return {"seen_msg": {}, "open": {"TLX": t}, "closed": {},
            "alerts_today": 0, "shadow": {}}


# ---- 1. the race: cancel OK but it FILLED -> book it ----------------------
STATE.update(canceled=False, mode="race")
st = _st()
jp.manage_once(st)
_check = st.get("closed", {}).get("TLX")
check("D173: the post-cancel fill is BOOKED (+$1,150 on 25.70 -> 14.20)",
      _check is not None and abs(float(_check.get("pnl")) - 1150.0) < 0.01,
      str(_check.get("pnl") if _check else None))
check("D173: no reprice/close retry issued (the flat loop never starts)",
      not REPRICED, str(REPRICED))
check("D173: the trade is out of the open book",
      "TLX" not in st.get("open", {}), str(list(st.get("open", {}))))

# ---- 2. unconfirmed cancel -> the order id is KEPT, nothing repriced ------
REPRICED.clear(); PUSHES.clear()
STATE.update(canceled=False, mode="unconfirmed")
st = _st()
jp.manage_once(st)
_t = st["open"].get("TLX")
check("D173: an unconfirmed cancel keeps the order id (never drops a fill)",
      _t is not None and _t.get("close_order_id") == "42130565",
      str(_t.get("close_order_id") if _t else None))
check("D173: an unconfirmed cancel does not reprice",
      not REPRICED, str(REPRICED))

# ---- 3. the NORMAL path: a confirmed cancel still reprices (regression) ---
REPRICED.clear()
STATE.update(canceled=False, mode="canceled")
st = _st()
jp.manage_once(st)
check("D173: a confirmed cancel still reprices the close (no regression)",
      REPRICED and REPRICED[0][0] == "TLX" and "D137 reprice" in REPRICED[0][1],
      str(REPRICED))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
