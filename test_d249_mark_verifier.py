"""test_d249_mark_verifier.py — an unverifiable mark never judges the exit
(2026-12-05, the TL4938 autopsy: "booked +300 and tape -10 which means we
lost 290..?" — no: the tape anchored a stale touch-quote 6.80 while the
spot said the package was worth <=3; the executed fill 3.70 rode the
bounce and was the real price).

D249: the decision mark stashes only when it verifies at its own moment
(the intrinsic floor to the spot-implied cap). Rejected -> the executed
fill judges the tape AND the book. Both columns converge.

Run: python test_d249_mark_verifier.py   (exit 0 = green)
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp             # noqa: E402

FAILS = []
def check(name, got, want):
    ok = got == want
    print(f"{'PASS' if ok else 'FAIL'}  {name}  = {got!r}"
          + ("" if ok else f"  want {want!r}"))
    if not ok:
        FAILS.append(name)

jp.push = lambda t, s: None
jp.ledger_row = lambda r: None
jp.save_state = lambda st: None
jp.log = lambda m: None
jp._lc_finish = lambda *a, **k: None
jp.tape_truth_pnl_real = jp.tape_truth_pnl

def mk38():
    return {"id": "TL38", "instrument": "SPXW", "symbol": "SPXW",
            "opt_underlying": "SPX", "direction": "short",
            "executor": "tradier", "entry": 6.7, "tape_entry": 6.7, "qty": 1,
            "legs": [[7315.0, "put", "sell"], [7300.0, "put", "buy"]]}

print("D249 — the TL4938 shape: the stale mark cannot judge")
jp._under_quote = lambda u: 7335.0              # the bounce spot
jp._spot_bound = lambda t: 4.0                  # the package worth <=4
t = mk38()
jp._stash_exit_mark(t, 6.80)                    # the stale touch-quote
check("the impossible mark never stashes", t.get("_exit_mark"), None)
jp.book_tradier_close(t, 3.70, {})
check("the book judges the executed fill (+300)", t.get("pnl"), 300.0)
check("the tape judges the same fill",
      jp.tape_truth_pnl_real(mk38(), 3.70), 300.0)

print("D249 — the TL4949 shape: the plausible mark judges")
jp._under_quote = lambda u: 7315.0
jp._spot_bound = lambda t: 15.0
t2 = {"id": "TL49", "instrument": "SPXW", "symbol": "SPXW",
      "opt_underlying": "SPX", "direction": "short",
      "executor": "tradier", "entry": 6.8, "tape_entry": 6.8, "qty": 1,
      "legs": [[7330.0, "put", "sell"], [7315.0, "put", "buy"]]}
jp._stash_exit_mark(t2, 10.40)
check("the plausible mark stashes", t2.get("_exit_mark"), 10.40)
jp.book_tradier_close(t2, 4.10, {})
check("the gift fill books at the judged mark (-360)", t2.get("pnl"), -360.0)

print("D249 — the mark above the spot-implied cap is rejected too")
jp._spot_bound = lambda t: 3.0
t3 = mk38()
jp._stash_exit_mark(t3, 6.80)
check("the above-cap mark never stashes", t3.get("_exit_mark"), None)

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
