"""test_d216_mark_sanity.py — a fire needs an EXPLICABLE mark (D216).

Incident (2026-12-02): three exits FIRED on chain mids the D129 referee
only questioned after the fill — TL4857's stop on a 15.10 mid (the fill
9.85, the spot-implied bound 11.00) · MU's target on a 27.77 mid (the
fill 11.70) · MSFT's stop on a 2.32 mid (the fill 1.69). The marks are
real-time quotes, but thin/0DTE chains quote GAPPY mids — a mid above
what the package can legally reach at the real spot is not a fire level.
D216 gates every quote-based stop/target fire:
  BOUND   verticals: mark <= anchor_close_cap at the real spot (D140);
  CONFIRM the fire must reproduce on a fresh re-quote within 15%.

Run: python test_d216_mark_sanity.py   (exit 0 = green)
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp             # noqa: E402

FAILS = []


def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)


jp.save_state = lambda st: None
jp.push = lambda t, s: None
jp.ledger_row = lambda r: None
jp.time.sleep = lambda s: None

# the TL4857 shape: a 20-wide 7410/7430 call spread, spot 7416
LEGS = [[7410.0, "call", "sell"], [7430.0, "call", "buy"]]
jp._under_quote = lambda u: 7416.0
# anchor_close_cap at spot 7416: min(20, intrinsic 6 + tv 5) = 11.00

t_spread = {"id": "X1", "instrument": "SPXW", "legs": LEGS}
t_single = {"id": "X2", "instrument": "MU", "legs": []}

# ---- 1. the BOUND: the gappy mid above the spot-implied cap is held ------
ok, why = jp.mark_fire_ok(t_spread, 15.10, lambda: 15.10)
check("D216: a vertical mark above the spot-implied bound is HELD",
      ok is False and "bound" in why, why)

# ---- 2. a plausible mark that confirms fires -----------------------------
ok, why = jp.mark_fire_ok(t_spread, 9.85, lambda: 9.90)
check("D216: a plausible vertical mark that confirms FIRES", ok is True, why)

# ---- 3. the CONFIRM: a one-tick glitch does not reproduce ----------------
ok, why = jp.mark_fire_ok(t_spread, 10.50, lambda: 8.00)
check("D216: a mark that fails the re-quote is HELD (glitch)",
      ok is False and "confirm" in why, why)

# ---- 4. singles get the confirm (no vertical cap to apply) ---------------
ok, why = jp.mark_fire_ok(t_single, 27.77, lambda: 11.70)
check("D216: a single-option mark that fails the re-quote is HELD",
      ok is False, why)
ok, why = jp.mark_fire_ok(t_single, 11.70, lambda: 11.75)
check("D216: a single-option mark that confirms FIRES", ok is True, why)

# ---- 5. the manage path holds the fire end-to-end ------------------------
CLOSES = []


def _fake_close(t, price, reason, st):
    CLOSES.append((t.get("id"), reason))


jp.close_trade = _fake_close
jp.manage_armed = lambda st: None
jp.settle_expired = lambda st: None
import entry_confidence as _ec                     # noqa: E402
_ec.flow_exit_pass = lambda st: 0

# a 10-wide whose stop (2.10) sits BELOW the spot-implied bound (2.50 at
# spot 7416: intrinsic 0 + tv 2.5) — so the CONFIRM is the deciding gate
LEGS2 = [[7410.0, "call", "sell"], [7420.0, "call", "buy"]]
_st = {"open": {"X3": {"id": "X3", "instrument": "SPXW", "direction": "short",
                       "entry": 1.5, "qty": 1, "expiry": "2026-12-31",
                       "status": "open_tradier", "executor": "tradier",
                       "legs": LEGS2, "stop": 2.10, "targets": [],
                       "pnl": None, "opened": "2026-12-03 09:00:00"}},
       "closed": {}, "armed": {}, "seen_msg": {}, "alerts_today": 0}

# the stop is crossed by a mark that no longer reproduces: the manage read
# is 2.20 -> the confirm re-quote lands at 1.50 (32% away) -> held
_reads = iter([2.20, 1.50])
jp.spread_mark = lambda t: next(_reads)
jp.manage_once(_st)
check("D216: manage holds the stop when the mark does not confirm",
      not CLOSES and "X3" in _st["open"], str(CLOSES))

# and the same trade with a confirming mark DOES close
_reads = iter([2.20, 2.25])
jp.spread_mark = lambda t: next(_reads)
jp.manage_once(_st)
check("D216: manage fires the stop once the mark confirms",
      any(c[0] == "X3" for c in CLOSES), str(CLOSES))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
