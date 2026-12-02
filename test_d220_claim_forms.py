"""test_d220_claim_forms.py — the claim-detector completion (D220).

The 2026-12-02 audit (msg 4852/4855): two claim forms slipped both lanes —
  '$350 per contract, with 15 contracts, nearly 4.5K'  (the money form)
  'Take gains, 35% again'                              (the status % beside
                                                        an exit verb — the
                                                        size-form guard ate
                                                        it across the comma)
Both are INFORMATIONAL claims (the scorecard), never orders — but the D211
goal is every stated claim scoreable. Fixes: the size-form guard stops at a
clause boundary (the comma), the command-suppressor exempts the standalone
status tail ('% again/down/up/now/as of'), and the money form accepts
'$N per contract'.

Run: python test_d220_claim_forms.py   (exit 0 = green)
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import b2_advisory as b2             # noqa: E402
import mental_advisory as ma         # noqa: E402

FAILS = []


def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)


def mental_claim(t):
    return ma._claim(t, {}, {})


def b2_claim(t):
    return b2._claim_status(t, {})


# ---- 1. the two missed forms now capture -------------------------------
c = mental_claim("Take gains, 35% again")
check("D220: the status % beside an exit verb is a claim (mental)",
      c is not None and c[0] == "claim", str(c))
c = b2_claim("Take gains, 35% again")
check("D220: the status % beside an exit verb is a claim (b2)",
      c is not None and c[0] == "claim-status", str(c))
c = mental_claim("$350 per contract, with 15 contracts, nearly 4.5K")
check("D220: the '$N per contract' money form is a claim",
      c is not None and c[0] == "claim", str(c))

# ---- 2. the size form stays silent (the action, not a claim) ----------
check("D220: 'trim 80% on rut bear calls' stays silent (mental)",
      mental_claim("trim 80% on rut bear calls") is None)
check("D220: 'take 50% off here' stays silent (b2)",
      b2_claim("take 50% off here") is None)

# ---- 3. the D211 rules are unregressed --------------------------------
check("D220: '100% on X, Pl book gains' still records",
      mental_claim("100% on IWM Puts, Pl book gains") is not None)
check("D220: the bare status '40% down' still records",
      mental_claim("40% down") is not None)
check("D220: the discount guard stays (the promo is not a claim)",
      mental_claim("50% off with promo code SAVE") is None)

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
