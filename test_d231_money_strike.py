"""test_d231_money_strike.py — a $-money is never a strike (D231).

Msg 4898's buy-back report: 'Buying back 7400/7415 Bear calls at $180'
minted a phantom buy-180C leg (the D95 median guard then parked the
report as 'chart annotations'). Harmless there — but the same parse
family sits under every call. The legs must be grounded in real strikes.

Run: python test_d231_money_strike.py   (exit 0 = green)
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp             # noqa: E402

FAILS = []
def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)

tl, _, cr = jp.text_struct("Buying back 7400/7415 Bear calls at $180, "
                           "we collected $750 yesterday")
check("D231: '$180' mints no leg (the 4898 shape)",
      [l.get("strike") for l in tl] == [7400.0, 7415.0], str(tl))
check("D231: the credit still parses from the $-form",
      cr is not None and float(cr) > 0, str(cr))

tl2, _, _ = jp.text_struct("Sell SPX 7410C n Buy 7430C n collect $880 to $890")
check("D231: the normal legs are untouched",
      [l.get("strike") for l in tl2] == [7410.0, 7430.0], str(tl2))

tl3, _, _ = jp.text_struct("Buy 180C n Sell 190C n collect $50")
check("D231: a real low strike (180C) is kept",
      [l.get("strike") for l in tl3] == [180.0, 190.0], str(tl3))

tl4, _, _ = jp.text_struct("Sell QQQ 665/667 Bear calls for 12/3 n collect $107")
check("D231: the shorthand pair is untouched",
      [l.get("strike") for l in tl4] == [665.0, 667.0], str(tl4))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
