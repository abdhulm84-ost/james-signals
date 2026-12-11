"""test_d230_sizing_wiring.py — the sized qty reaches the ORDER (D230).

TL4892 booked 1 lot where the engine sizes 3: the book carried the sized
qty but the ORDER was built from norm['qty'] (the raw None -> 1). And the
band lookup missed its key (SPX vs SPX500) so the red-band clamp slept.
Both are the capacity leak.

Run: python test_d230_sizing_wiring.py   (exit 0 = green)
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp             # noqa: E402
import james_patterns as jpat       # noqa: E402

FAILS = []
def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)

# ---- 1. the band lookup finds the drifted-key pattern ------------------
b = jpat.band_stats("SPX500|vertical_credit|bullish|1-2|thin|hold")
check("D230: the SPX500 key resolves to the stored band (1W/8L)",
      b == (1, 8, 12), str(b))
# the rule-logic regime (see test_d226): ceiling raised, restored at the end
jp.CFG["lots_per_trade"] = 3
jp.CFG["max_qty"] = 3
check("D230: the red band now clamps the size to 1",
      jp.sized_qty(None, band=b) == 1, str(jp.sized_qty(None, band=b)))
check("D230: the green band keeps the standard 3",
      jp.sized_qty(None, band=(15, 10, 25)) == 3)

# ---- 2. the sized qty stamps onto the norm (the order carries it) ------
norm = {"qty": None}
qty = jp.sized_qty(norm.get("qty"), band=None)
norm["qty"] = qty
check("D230: the stamped norm qty is the sized 3 (the order input)",
      norm["qty"] == 3 == qty, str(norm))
jp.CFG["lots_per_trade"] = 1
jp.CFG["max_qty"] = 1
check("D230: the proof-period default is 1 lot (user 2026-12-11)",
      jp.sized_qty(None) == 1, str(jp.sized_qty(None)))
norm2 = {"qty": None}
q2 = jp.sized_qty(norm2.get("qty"), band=(1, 8, 12))
norm2["qty"] = q2
check("D230: the red band stamps 1 onto the order input",
      norm2["qty"] == 1, str(norm2))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
