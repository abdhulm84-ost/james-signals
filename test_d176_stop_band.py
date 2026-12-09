"""test_d176_stop_band.py — no stop/target fires on an impossible mark (D176).

TL4696 (2026-11-27): the stop fired on a mark of 36.00 for a 35-WIDE spread
(a post-close bad print — the mark was physically impossible) and tried to
close a position the quote could not price. A spread's mark lives in [0,
width]; a premium cannot be negative or non-finite. Impossible marks are now
ignored for the cycle: the position stays, the band notes it. (A merely
STALE but in-range mark is the D140 anchor's problem, not this one's.)

Run: python test_d176_stop_band.py   (exit 0 = green)
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp
# the D252 weekend guard: these fire tests are in-session
jp.market_open_now = lambda: True          # noqa: E402

FAILS = []


def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)


_WIDE = {"legs": [[7225.0, "call", "sell"], [7260.0, "call", "buy"]]}

# ---- 1. the band unit ----------------------------------------------------
check("D176: a spread mark above its width is impossible (TL4696: 36 > 35)",
      jp.stop_mark_ok(36.0, dict(_WIDE)) is False)
check("D176: an in-range spread mark passes",
      jp.stop_mark_ok(14.2, dict(_WIDE)) is True)
check("D176: the width gets a small tolerance (half a point / 2%)",
      jp.stop_mark_ok(35.4, dict(_WIDE)) is True
      and jp.stop_mark_ok(36.0, dict(_WIDE)) is False)
check("D176: a negative premium is impossible",
      jp.stop_mark_ok(-1.0, {}) is False)
check("D176: NaN / infinity are impossible",
      jp.stop_mark_ok(float("nan"), {}) is False
      and jp.stop_mark_ok(float("inf"), {}) is False)
check("D176: a single-option mark just needs to be non-negative",
      jp.stop_mark_ok(6.45, {}) is True)
check("D176: garbage input fails closed",
      jp.stop_mark_ok("x", dict(_WIDE)) is False)

# ---- 2. the manage: the TL4696 stop never fires on 36.00 ------------------
CLOSED, PUSHES, ROWS = [], [], []
jp.save_state = lambda st: None
jp.push = lambda t, s: PUSHES.append(t)
jp.ledger_row = lambda r: ROWS.append(r)
jp.close_trade = lambda t, px, reason, st: CLOSED.append((t["id"], px, reason))
jp.time.sleep = lambda s: None

_MARK = {"v": 36.00}
jp.spread_mark = lambda t: _MARK["v"]


def _pos(stop, targets=None):
    return {"TLX": {"id": "TLX", "instrument": "SPXW", "status": "open_tradier",
                    "executor": "tradier", "direction": "short", "qty": 1,
                    "entry": 25.7, "expiry": "2026-11-27", "stop": stop,
                    "targets": targets or [],
                    "legs": [[7225.0, "call", "sell"], [7260.0, "call", "buy"]]}}


st = {"seen_msg": {}, "open": _pos(35.98), "closed": {}, "alerts_today": 0,
      "shadow": {}}
jp.manage_once(st)
check("D176: the TL4696 geometry (stop 35.98, mark 36.00) never closes",
      not CLOSED, str(CLOSED))
check("D176: the impossible mark is called out (BAD MARK push)",
      any("BAD MARK" in p for p in PUSHES), str(PUSHES[:1]))
check("D176: the position stays open (not booked on garbage)",
      "TLX" in st["open"], str(list(st["open"])))

# the same position with a plausible mark >= stop: the stop FIRES (regression)
CLOSED.clear(); PUSHES.clear()
# D249 doctrine: the mark must verify inside the spot-implied band
# (the cap 8.75) AND sit at/above the stop to fire
_MARK["v"] = 8.5
st = {"seen_msg": {}, "open": _pos(8.0), "closed": {}, "alerts_today": 0,
      "shadow": {}}
jp.manage_once(st)
check("D176: a plausible mark at/above the stop still fires (no regression)",
      CLOSED and CLOSED[0][0] == "TLX", str(CLOSED))

# a bad mark must not fire a TARGET either
CLOSED.clear(); PUSHES.clear()
_MARK["v"] = 36.00
st = {"seen_msg": {}, "open": _pos(None, [5.0]), "closed": {},
      "alerts_today": 0, "shadow": {}}
jp.manage_once(st)
check("D176: an impossible mark fires no target either",
      not CLOSED, str(CLOSED))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
