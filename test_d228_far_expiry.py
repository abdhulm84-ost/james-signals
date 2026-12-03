"""test_d228_far_expiry.py — the wrong-contract guard for STATED dates (D228).

Msg 4882: 'Sell spx 7410c n buy 7430c collect $930-940 for 11/3' — the
'11/3' rolled to Nov-2027 (the LEAPS); the 9.30 limit rested on a contract
that can never fill at that price while his own 15 lots filled 9.30 on the
12/03 0DTE and won. D206 parks GUESSED dates; D228 parks the STATED ones
beyond the horizon (his calls are 0DTE-2wk).

Run: python test_d228_far_expiry.py   (exit 0 = green)
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp             # noqa: E402

FAILS = []
def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)

check("D228: the rolled LEAPS (2027-11-03) is far",
      jp._expiry_far("2027-11-03") is True)
check("D228: the 0DTE (12/04) passes",
      jp._expiry_far("2026-12-04") is False)
check("D228: the 2-week earnings play (12/20) passes",
      jp._expiry_far("2026-12-20") is False)
check("D228: the 6-week (2027-01-15) is within the 45-day horizon",
      jp._expiry_far("2027-01-15") is False)
jp.CFG["max_expiry_days"] = 30
check("D228: the horizon is configurable",
      jp._expiry_far("2027-01-15") is True)
jp.CFG["max_expiry_days"] = 45
check("D228: an unparseable expiry is not far (never blocks on bad data)",
      jp._expiry_far(None) is False and jp._expiry_far("nonsense") is False)

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
