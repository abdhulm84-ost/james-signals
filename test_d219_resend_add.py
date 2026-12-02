"""test_d219_resend_add.py — his fresh re-call of an open structure = the ADD.

User 2026-12-03 ("yep add-on"): when James re-calls a spread we already
hold, he is scaling in — the pipeline must add, not ack. The 2026-12-02
shadow ledger scored the plain re-calls "MISSED TRADE (ack cost us)"
(+$550..620 each: msgs 4560/4602/4704/4712). The explicit add language
('add more', 'double size') already did this (D151-era); D219 broadens the
trigger to any fresh re-call, with the guards: fresh ids only (the
place.txt re-jobs end R/A and can never loop), the stated expiry must
agree with the booked one, and the per-structure add cap (default 3).

Run: python test_d219_resend_add.py   (exit 0 = green)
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


POS = {"id": "T1", "instrument": "SPXW", "expiry": "2026-12-04",
       "status": "open_tradier", "adds": []}
TXT = "Sell SPX 7310C n Buy 7325C n collect $620 to $630 for Friday"

# ---- 1. the plain re-call is the add (the core rule) ---------------------
check("D219: a fresh re-call of the open structure is the ADD",
      jp._resend_add_hit(TXT, dict(POS), "4712") is True)

# ---- 2. the place.txt re-jobs can never re-trigger ----------------------
check("D219: a re-job id (…R) cannot fire the add",
      jp._resend_add_hit(TXT, dict(POS), "4712R") is False)
check("D219: an add-job id (…A) cannot fire the add",
      jp._resend_add_hit(TXT, dict(POS), "4712A") is False)

# ---- 3. the expiry must agree with the booked one ----------------------
check("D219: a conflicting stated date refuses the add",
      jp._resend_add_hit("Sell SPX 7310C n Buy 7325C n collect $620 "
                         "for 11/24", dict(POS), "4712") is False)
check("D219: a matching stated date allows the add",
      jp._resend_add_hit("Sell SPX 7310C n Buy 7325C n collect $620 "
                         "for 12/4", dict(POS), "4712") is True)

# ---- 4. the cap bounds the scale-in ------------------------------------
p3 = dict(POS)
p3["adds"] = [{"qty": 3}, {"qty": 3}, {"qty": 3}]
check("D219: the add cap (3) refuses the 4th",
      jp._resend_add_hit(TXT, p3, "4712") is False)

# ---- 5. the off-switch keeps the old ack behaviour ---------------------
jp.CFG["resend_add"] = False
check("D219: resend_add off keeps the ack-only behaviour",
      jp._resend_add_hit(TXT, dict(POS), "4712") is False)
jp.CFG["resend_add"] = True

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
