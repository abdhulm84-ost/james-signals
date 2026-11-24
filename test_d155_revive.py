"""test_d155_revive.py — a close order that goes quiet must not strand the
position in close_pending (incident TL4567, 2026-11-24).

The D137 market-escape placed after the options close sits "open" in the
sandbox forever — never routes, never expires. check_tradier_close only
reacted to terminal statuses, so the position hung in close_pending while
the mark recovered 15.50 -> 7.15. Fix: a non-terminal order older than 30m
is cancelled and the position reverts to open (stop/targets re-armed), the
same treatment an expired order gets.

Run: python test_d155_revive.py   (exit 0 = green)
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


ST_CLOSE = [("open", None)]     # (status, fill) from _tradier_close_status
CANCELLED = []
LEDGER, PUSHES = [], []
jp._tradier_close_status = lambda oid: ST_CLOSE[0]
jp.ledger_row = lambda r: LEDGER.append(r)
jp.push = lambda t, s: PUSHES.append(t)
jp.save_state = lambda st: None
jp.book_tradier_close = lambda t, f, st: (_ for _ in ()).throw(
    AssertionError("must not book"))


class _FakeT:
    def cancel(self, oid):
        CANCELLED.append(oid)
        return True, ""


jp._TRADIER = lambda: _FakeT()


def mk(st_note="close_pending", age_s=7200, id="TZ"):
    return {"id": id, "instrument": "SPXW", "status": st_note,
            "close_order_id": "OID9", "lim_at": time.time() - age_s,
            "lim_refresh": 3, "_lim_escape": True, "entry": 8.0,
            "stop": 11.2, "close_reason": "stop hit"}


# ---- 1. zombie order (open, 2h old) -> cancel + revert --------------------
st = {"open": {"TZ": mk()}}
jp.check_tradier_close(st["open"]["TZ"], st)
t = st["open"]["TZ"]
check("D155: quiet non-terminal order (>30m) is cancelled",
      CANCELLED == ["OID9"], str(CANCELLED))
check("D155: position reverts to open (stop/targets re-arm)",
      t["status"] == "open_tradier" and "close_order_id" not in t,
      str(t.get("status")))
check("D155: revive is loud (push + ALERT ledger row)",
      any("CLOSE REVIVED" in p for p in PUSHES)
      and any(r.get("event") == "ALERT" for r in LEDGER))

# ---- 2. fresh non-terminal order -> leave it alone ------------------------
CANCELLED.clear(); PUSHES.clear()
st2 = {"open": {"TZ2": mk(st_note="close_pending", age_s=60, id="TZ2")}}
jp.check_tradier_close(st2["open"]["TZ2"], st2)
check("D155: a fresh resting close is never disturbed",
      not CANCELLED and st2["open"]["TZ2"]["status"] == "close_pending",
      str((CANCELLED, st2["open"]["TZ2"]["status"])))

# ---- 3. terminal statuses keep the EXISTING behaviour --------------------
CANCELLED.clear(); PUSHES.clear()
ST_CLOSE[0] = ("expired", None)
st3 = {"open": {"TZ3": mk(id="TZ3")}}
jp.check_tradier_close(st3["open"]["TZ3"], st3)
check("D155: the original expired-order path is intact",
      st3["open"]["TZ3"]["status"] == "open_tradier"
      and not CANCELLED, str((st3["open"]["TZ3"]["status"], CANCELLED)))

ST_CLOSE[0] = ("filled", 7.5)
BOOKED = []
jp.book_tradier_close = lambda t, f, st: BOOKED.append(t["id"])
st4 = {"open": {"TZ4": mk(id="TZ4")}}
jp.check_tradier_close(st4["open"]["TZ4"], st4)
check("D155: a real fill still books", BOOKED == ["TZ4"], str(BOOKED))

# ---- 4. never raises ------------------------------------------------------
jp._tradier_close_status = lambda oid: 1 / 0
try:
    jp.check_tradier_close(mk(), {"open": {}})
    ok = True
except Exception:
    ok = False
check("D155: errors never escape the manage pass", ok)

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
