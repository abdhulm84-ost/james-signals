"""test_d259_expiry_filter.py — the referee reads the RIGHT book
(2026-12-07, the scoring of msg 4963: the bare 7290P read 97.85 from
far-month prints while his 12/07 spread traded single digits).

The mold lesson: the tools answer the question they are ASKED. The
strike alone mixes expiries; the trade's expiry filters the tape to the
contract that actually exists in his message.

Run: python test_d259_expiry_filter.py   (exit 0 = green)
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import flow_feed as ff              # noqa: E402

FAILS = []
def check(name, got, want):
    ok = got == want
    print(f"{'PASS' if ok else 'FAIL'}  {name}  = {got!r}"
          + ("" if ok else f"  want {want!r}"))
    if not ok:
        FAILS.append(name)

ROWS = [
    # the far-month book (the misleading 97.85 prints)
    {"strike": 7290, "option_type": "put", "theo": "97.85", "premium": "68495",
     "expiry": "2027-01-15", "executed_at": "2099-01-01T00:00:00Z"},
    {"strike": 7290, "option_type": "put", "theo": "97.85", "premium": "29355",
     "expiry": "2027-01-15", "executed_at": "2099-01-01T00:00:00Z"},
    # his book (the 12/07 spread legs)
    {"strike": 7290, "option_type": "put", "theo": "8.20", "premium": "32800",
     "expiry": "2026-12-07", "executed_at": "2099-01-01T00:00:00Z"},
    {"strike": 7275, "option_type": "put", "theo": "2.10", "premium": "8400",
     "expiry": "2026-12-07", "executed_at": "2099-01-01T00:00:00Z"},
]
ff.flow_recent = lambda *a, **k: ROWS

print("D259 — the bare read mixes the books (the old shape)")
r = ff.strike_referee("SPX", 7290, "put", minutes=60 * 24 * 365)
check("the mixed theo average (the old misleading read)",
      round(r[0], 2) if r else None, 67.97)
check("the mixed count", r[1] if r else None, 3)

print("D259 — the expiry filter reads HIS book")
r = ff.strike_referee("SPX", 7290, "put", minutes=60 * 24 * 365,
                      expiry="2026-12-07")
check("the 12/07 theo only", r[0] if r else None, 8.20)
check("the 12/07 count", r[1] if r else None, 1)

r = ff.strike_referee("SPX", 7275, "put", minutes=60 * 24 * 365,
                      expiry="2026-12-07")
check("the long-leg book reads too", r[0] if r else None, 2.10)

print("D259 — an absent book says nothing (never a guess)")
r = ff.strike_referee("SPX", 7290, "put", minutes=60 * 24 * 365,
                      expiry="2026-12-31")
check("no prints in that expiry -> None", r, None)

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
