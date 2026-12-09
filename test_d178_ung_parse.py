"""test_d178_ung_parse.py — a ticket's expiry date is not strikes (D178).

msg 4739 (2026-11-27): the painted ticket 'BUY TO OPEN 5 UNG 10.000 C
12/02/ LIMIT at 0.26 DAY FILLED' parsed as THREE strikes ([10, 12, 2] — the
date 12/02 read as a slash pair) and the median guard parked a legit
single-option ticket ("STRIKE OFF THEIR OWN SCALE: 2 beside a median of 10").
text_strikes already skipped the date; text_spread/text_struct had drifted
(the D126 lesson: ONE definition, both parsers).

Run: python test_d178_ung_parse.py   (exit 0 = green)
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp          # noqa: E402

FAILS = []


def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)


TICKET = ("BUY TO OPEN 5 UNG 10.000 C 12/02/ LIMIT at 0.26 DAY FILLED "
          "with 5 filled at average")

# ---- 1. the incident: the ticket parses as ONE leg ------------------------
legs, flags, cr = jp.text_struct(TICKET)
check("D178: the UNG ticket parses as ONE leg (the 10C), not three",
      len(legs) == 1 and legs[0]["strike"] == 10.0
      and legs[0]["right"] == "call" and legs[0]["action"] == "buy",
      str(legs))
check("D178: text_struct and text_strikes AGREE on the strike set",
      {l["strike"] for l in legs} == set(jp.text_strikes(TICKET)),
      str((legs, jp.text_strikes(TICKET))))
check("D178: the single flag is set (routing sees one leg)",
      "single" in flags, str(flags))

# ---- 2. regressions: every real form still parses -------------------------
n_legs, _, _ = jp.text_struct("Sell SPX 7240C n Buy 7260C n collect $915 "
                              "for 11/27")
check("D178: the n-form vertical still parses (7240/7260)",
      [(l["strike"], l["action"]) for l in n_legs]
      == [(7240.0, "sell"), (7260.0, "buy")], str(n_legs))

s_legs, _, _ = jp.text_struct("Sell SPX 7310/7325 bear calls")
check("D178: the slash-pair form still parses (7310/7325 -> the D225 vertical)",
      [(l["strike"], l["action"]) for l in s_legs]
      == [(7310.0, "sell"), (7325.0, "buy")], str(s_legs))

d_legs, _, _ = jp.text_struct("Sell QQQ 697P n Buy 695P exp 11/27 collect $91")
check("D178: an explicit exp-date after legs still parses (697/695)",
      [(l["strike"], l["action"]) for l in d_legs]
      == [(697.0, "sell"), (695.0, "buy")], str(d_legs))

check("D178: a bare M/D NOT after a strike+right is untouched "
      "('collect $620 for 11/27' keeps its legs)",
      [(l["strike"], l["action"]) for l in
       jp.text_struct("Sell SPX 7310C n Buy 7325C collect $620 for 11/27")[0]]
      == [(7310.0, "sell"), (7325.0, "buy")])

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
