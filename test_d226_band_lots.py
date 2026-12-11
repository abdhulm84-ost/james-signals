"""test_d226_band_lots.py — the red band holds 1 lot (D226).

User 2026-12-03: 'winning % 1 out 8 and i will go as per the advise if
you're confident then bump =3' -> 'leave it to one'. The class band is the
class's OWN record (unlike the quality score, which we refuted): a clearly
red band (win% < 40%, n>=3) holds 1 lot until its sample firms up; the
flat-3 stays for the standard classes.

Run: python test_d226_band_lots.py   (exit 0 = green)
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

# the rule-logic regime: raise the ceiling so the band rules stay testable
# (the proof-period default of 1 lot is pinned at the end of this file)
jp.CFG["lots_per_trade"] = 3
jp.CFG["max_qty"] = 3
check("D226: the red band (1W/8L) holds 1 lot",
      jp.sized_qty(None, band=(1, 8, 12)) == 1)
check("D226: the green band keeps the standard 3",
      jp.sized_qty(None, band=(15, 10, 25)) == 3)
check("D226: no band = the standard 3",
      jp.sized_qty(None, band=None) == 3)
check("D226: even a stated 3 clamps to 1 on the red band",
      jp.sized_qty(3, band=(1, 8, 12)) == 1)
check("D226: the thin sample (n<3) is not 'red' by itself",
      jp.sized_qty(None, band=(0, 1, 1)) == 3)
check("D226: the band_stats lookup returns the triple",
      isinstance(jpat.band_stats("SPX|vertical_credit|bullish|1-2|thin|hold"), tuple))
jp.CFG["lots_per_trade"] = 1
jp.CFG["max_qty"] = 1
check("D226: the proof-period default is 1 lot (user 2026-12-11)",
      jp.sized_qty(None) == 1 and jp.sized_qty(5) == 1,
      f"{jp.sized_qty(None)}/{jp.sized_qty(5)}")

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
