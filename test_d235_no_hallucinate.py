"""test_d235_no_hallucinate.py — the tape never speaks without verification.

The crash's gappy mids wrote -740/-1420 tape reads on two WINNERS (the
$2,650 production-estimate gap the user caught). D235: the mark sets the
tape number only when the spot-bound VERIFIES it; an unverifiable mark
returns None and the estimate falls back to the booked. The scorecard's
read-time divergence guard covers the historical rows.

Run: python test_d235_no_hallucinate.py   (exit 0 = green)
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp             # noqa: E402

FAILS = []
def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)

T = {"legs": [[7365.0, "call", "sell"], [7390.0, "call", "buy"]], "qty": 1,
     "direction": "short", "tape_entry": 7.15, "_exit_mark": 14.55}

jp._anchor_spot = lambda *a, **k: None
check("D235: the unverifiable phantom mark never sets the tape number",
      jp.tape_truth_pnl(dict(T), 11.3) is None)

jp._anchor_spot = lambda *a, **k: 7310.0
check("D235: the verified spot caps the mark at the bound",
      jp.tape_truth_pnl(dict(T), 11.3) == 90.0, str(jp.tape_truth_pnl(dict(T), 11.3)))

t2 = {"legs": [[7410.0, "call", "sell"], [7430.0, "call", "buy"]], "qty": 1,
      "direction": "short", "tape_entry": 8.8, "_exit_mark": 6.0}
check("D235: the clean mark still speaks (the normal case)",
      jp.tape_truth_pnl(t2, 5.9) == 380.0, str(jp.tape_truth_pnl(t2, 5.9)))

check("D235: the width fallback path exists (the canon spot fallback)",
      callable(jp._spot_bound))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
