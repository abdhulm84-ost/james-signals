"""test_d223_intent_layer.py — the meaning read, not the grammar (D223).

User 2026-12-03: "we should understand his pattern, not the grammer part."
The clause layer reads each clause by what it SAYS. The observed misses
must capture; the entry credits, the sizes and the discounts must not.

Run: python test_d223_intent_layer.py   (exit 0 = green)
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import intent_layer as il           # noqa: E402
import mental_advisory as ma        # noqa: E402
import b2_advisory as b2            # noqa: E402

FAILS = []
def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)

# ---- 1. the observed misses capture ------------------------------------
check("D223: 'Take gains, 35% again' -> the claim beside the exit",
      il.claims_in("Take gains, 35% again") == ["+35%"],
      str(il.claims_in("Take gains, 35% again")))
check("D223: '$350 per contract, with 15 contracts, nearly 4.5K' -> claims",
      len(il.claims_in("$350 per contract, with 15 contracts, nearly 4.5K")) >= 1,
      str(il.claims_in("$350 per contract, with 15 contracts, nearly 4.5K")))
check("D223: '52 out of last 55 trades made gains' -> the qualitative claim",
      any(c.startswith("qualitative") for c in
          il.claims_in("52 out of last 55 trades made gains")),
      str(il.claims_in("52 out of last 55 trades made gains")))
check("D223: 'we collected around $750' -> the money claim (the report tense)",
      any(c.startswith("$") for c in il.claims_in("we collected around $750")),
      str(il.claims_in("we collected around $750")))
check("D223: 'Pl book gains, 40% on Bear calls one more time' -> the claim",
      il.claims_in("Pl book gains, 40% on Bear calls one more time") == ["+40%"],
      str(il.claims_in("Pl book gains, 40% on Bear calls one more time")))

# ---- 2. the non-claims stay silent ------------------------------------
check("D223: the entry credit is not a claim",
      il.claims_in("Sell SPX 7410C n Buy 7430C n collect $880 to $890 for today") == [],
      str(il.claims_in("Sell SPX 7410C n Buy 7430C n collect $880 to $890 for today")))
check("D223: the size action is not a claim",
      il.claims_in("trim 80% on rut bear calls") == [],
      str(il.claims_in("trim 80% on rut bear calls")))
check("D223: the discount is not a claim",
      il.claims_in("50% off with promo code SAVE") == [],
      str(il.claims_in("50% off with promo code SAVE")))

# ---- 3. the lanes take the intent layer --------------------------------
c = ma._claim("Take gains, 35% again", {}, {})
check("D223: the mental lane records the intent claim",
      c is not None and c[0] == "claim" and "D223" in c[1], str(c))
c = b2._claim_status("$350 per contract, with 15 contracts", {})
check("D223: the b2 lane records the intent claim",
      c is not None and c[0] == "claim-status" and "D223" in c[0] + c[1], str(c))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
