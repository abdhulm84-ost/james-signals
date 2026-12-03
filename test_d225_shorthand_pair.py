"""test_d225_shorthand_pair.py — 'X/Y Bear calls' is a vertical, not naked.

Msg 4879 ('QQQ 665/667 Bear calls for 12/3 n collect $107') parked as a
naked package (the D158 all-sells guard) — his standard shorthand parses
as TWO SHORTS. D225: 'Bear calls' resolves to sell-lower/buy-higher and
'Bull puts' mirrors; anything else keeps its old parse.

Run: python test_d225_shorthand_pair.py   (exit 0 = green)
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp             # noqa: E402

FAILS = []
def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)

tl, fl, cr = jp.text_struct("Place Limit order for QQQ 665/667 Bear calls for 12/3 n collect $107")
acts = [(l.get("strike"), str(l.get("action"))[:1]) for l in tl]
check("D225: '665/667 Bear calls' -> sell 665 / buy 667 (the vertical)",
      (665.0, "s") in acts and (667.0, "b") in acts, str(acts))
check("D225: the credit still parses", cr is not None and float(cr) > 0, str(cr))

tl2, _, _ = jp.text_struct("sell RUT 2725/2740 Bull puts n collect $500")
acts2 = [(l.get("strike"), str(l.get("action"))[:1]) for l in tl2]
check("D225: '2725/2740 Bull puts' -> sell 2740P / buy 2725P",
      (2740.0, "s") in acts2 and (2725.0, "b") in acts2, str(acts2))

t3 = jp._shorthand_pairs("7410/7430 calls collect $880")
check("D225: a family-less pair keeps its old parse",
      "Sell" not in t3, t3)

check("D225: the explicit forms are untouched",
      jp._shorthand_pairs("Sell SPX 7410C n Buy 7430C") == "Sell SPX 7410C n Buy 7430C")

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
