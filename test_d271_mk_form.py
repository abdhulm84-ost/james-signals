"""test_d271_mk_form.py — the MK single-option form parses (2026-12-10).

Msg 5032 "buy  MSTR   68C at  3.3 for  12/11 / Targets $4/5/6.6 / SL 1.7 -MK"
died as INVALID "entry signal but no instrument": the brain drops the
instrument on this shape and the bare-strike SPX heuristic cannot see it
(68 is two digits). The TEXT is deterministic — the form parse (the same
path as the 4033 IONQ rebuild) now carries the whole contract: underlying,
strike/right, premium, expiry AND his stated bracket (the Targets/SL block
— his stated levels are the law, D232).

Run: python test_d271_mk_form.py   (exit 0 = green)
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp                     # noqa: E402

FAILS = []


def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)


MSTR = ("buy  MSTR   68C at  3.3 for  12/11\n"
        "Targets $4/5/6.6\n"
        "SL 1.7\n\n-MK")

c = jp.text_option_card(MSTR)
check("the MK form parses", bool(c), str(c))
check("the form's underlying", c and c["underlying"] == "MSTR", str(c))
check("the form's strike/right", c and c["strike"] == 68.0 and c["right"] == "call", str(c))
check("the form's premium", c and c["entry"] == 3.3, str(c))
check("the form's stated stop (SL 1.7)", c and c["stop"] == 1.7, str(c))
check("the form's stated targets", c and c["targets"] == [4.0, 5.0, 6.6], str(c))
check("the form's expiry names 12/11", c and str(c.get("expiry") or "")[5:] == "12-11",
      str(c and c.get("expiry")))

# ---- end-to-end: the brain card without an instrument --------------
brain = {"instrument": None, "direction": "long", "action": "entry",
         "entry": None, "stop": None, "targets": [], "confidence": 60,
         "horizon": "", "rationale": "", "trim": None, "spread": None}
ok, reason, norm = jp.validate_card(dict(brain), MSTR)
check("the MSTR call is VALID (was 'no instrument')", ok is True, f"{reason}")
check("the instrument lands on the card", norm and norm.get("instrument") == "MSTR",
      str(norm and norm.get("instrument")))
check("the option contract lands", norm and (norm.get("option") or {}).get("strike") == 68.0,
      str(norm and norm.get("option")))
check("the premium lands", norm and norm.get("entry") == 3.3, str(norm and norm.get("entry")))
check("the stated stop lands", norm and norm.get("stop") == 1.7, str(norm and norm.get("stop")))
check("the stated targets land", norm and norm.get("targets") == [4.0, 5.0, 6.6],
      str(norm and norm.get("targets")))
check("the expiry lands", norm and str(norm.get("expiry") or "")[5:] == "12-11",
      str(norm and norm.get("expiry")))

# ---- the neighbouring classes stay put ----------------------------
check("a spread is still not a single contract",
      jp.text_option_card("Sell 7410P n Buy 7400P n collect $395") is None)
check("a bare index strike still resolves to SPX",
      (lambda r: r[0] is True and (r[2] or {}).get("instrument") == "SPX")(
          jp.validate_card(dict(brain), "sell 7275C for today - all in")),
      str(jp.validate_card(dict(brain), "sell 7275C for today - all in")[1]))
ok2, reason2, _ = jp.validate_card(dict(brain), "buy 68C at 3.3 for 12/11")
check("a nameless strike still refuses (no ticker to parse)",
      ok2 is False and reason2 == "entry signal but no instrument", str(reason2))
check("the IONQ contract keeps its shape",
      (lambda c2: c2 and c2["underlying"] == "IONQ" and c2["strike"] == 29.0
       and c2["entry"] == 0.8)(
           jp.text_option_card("buy  IONQ   29C at  0.8 for  11/6\n"
                               "Targets $1/1.3/1.7\nSL 0.4")),
      "IONQ regression")
check("the level line still parses to nothing",
      jp.text_option_card("7400 and 7430 targets for SPX") is None)

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)