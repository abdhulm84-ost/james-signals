"""test_d218_lots3.py — the sizing engine: the ceiling lifts 1 -> 3 (D218).

User 2026-12-03 ("lot: 3"): the qty-1 hard ceiling lifts to 3 and the
standard size is 3 lots on every taken trade — FLAT, because the same-day
calibration showed the quality/tier split does not predict outcomes
(47% vs 52% win), so no tier multiplier earns its place. A stated size
still wins within the ceiling; the book-capture exemption (ceiling=999,
HIS real positions) is untouched; resolve_qty's own ambiguity->1 doctrine
is untouched (the DEFAULT is supplied by sized_qty's caller contract).

Run: python test_d218_lots3.py   (exit 0 = green)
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


# ---- 1. the standard size is 1 (the 2026-12-11 proof-period rule) --------
check("D218: the standard size is 1 lot (the user's 2026-12-11 rule)",
      jp.sized_qty(None) == 1 and jp.sized_qty(0) == 1, str(jp.sized_qty(None)))

# ---- 2. a stated size wins within the ceiling ---------------------------
check("D218: a stated size clamps to the proof-period ceiling (2 -> 1)",
      jp.sized_qty(2) == 1, str(jp.sized_qty(2)))
check("D218: the ceiling clamps a stated 5 to 1",
      jp.sized_qty(5) == 1, str(jp.sized_qty(5)))
check("D218: a stated 1 stays 1 (his 1C words)",
      jp.sized_qty(1) == 1, str(jp.sized_qty(1)))

# ---- 3. the book-capture exemption is untouched -------------------------
check("D218: the book-capture ceiling=999 records his real 15",
      jp.resolve_qty(15, ceiling=999) == 15, str(jp.resolve_qty(15, ceiling=999)))

# ---- 4. resolve_qty's ambiguity->1 doctrine is untouched ----------------
check("D218: resolve_qty alone still defaults ambiguity to 1",
      jp.resolve_qty(None, None) == 1, str(jp.resolve_qty(None, None)))

# ---- 5. the config governs both the ceiling and the default -------------
jp.CFG["lots_per_trade"] = 2
jp.CFG["max_qty"] = 3
check("D218: lots_per_trade is honoured (config 2 -> 2, ceiling raised)",
      jp.sized_qty(None) == 2, str(jp.sized_qty(None)))
jp.CFG["lots_per_trade"] = 1
jp.CFG["max_qty"] = 1
check("D218: restored to the 1-lot proof-period default",
      jp.sized_qty(None) == 1, str(jp.sized_qty(None)))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
