"""test_d239 — the when-guard trim + the bare K-form claim (2026-12-04).

The user's 4909-4913 batch: msg 4910 'when you see 7380/7400 Bear calls in
gains, book gains on it' is a LIVE conditional exit (the observation scope)
and the PRE-guard's ' when ' blocked it; msg 4909 '20K+' is a gains claim
the _MONEY form (needs $ or 'nearly') never saw. The trim must not reopen
the advice class: the future-conditional ('book gains when it bounces')
and the past recaps ('we booked gains') stay out.

Run: python test_d239_when_kform.py   (exit 0 = green)
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import intent_layer as il            # noqa: E402
import james_pipe as jp              # noqa: E402

FAILS = []
def check(name, got, want):
    ok = got == want
    print(f"{'PASS' if ok else 'FAIL'}  {name}  = {got!r}"
          + ("" if ok else f"  want {want!r}"))
    if not ok:
        FAILS.append(name)

print("D239 — the when-guard trim (the exit side)")
check("4910 observation scope fires",
      jp.exit_command_wins("SPX came to 7387, when you see 7380/7400 Bear "
                           "calls in gains, book gains on it"), True)
check("trailing-when advice stays out",
      jp.exit_command_wins("book gains when it bounces"), False)
check("leading-when advice stays out",
      jp.exit_command_wins("when it bounces, book gains"), False)
check("future-stop is a level not an exit",
      jp.exit_command_wins("cut losses if it breaks 7400"), False)
check("recap 'we booked gains' stays out",
      jp.exit_command_wins("when it hit 7387 we booked gains"), False)
check("recap 'missed booking' stays out",
      jp.exit_command_wins("If anyone missed booking gains, still it is "
                           "in gains"), False)
check("advice 'should book ... when' stays out",
      jp.exit_command_wins("we should book gains when it bounces"), False)
check("hedge 'Pl book gains if still holding' fires",
      jp.exit_command_wins("Pl book gains if still holding Bear calls"), True)
check("hedge 'If online book gains' fires",
      jp.exit_command_wins("If online book gains"), True)
check("scope 'if anyone holding' fires",
      jp.exit_command_wins("Take gains on remaining Bull Puts if anyone "
                           "holding, holding Bear calls"), True)
check("plain exit fires",
      jp.exit_command_wins("Pl book gains on the 7405/7420"), True)
check("mixed: live exit + future add fires",
      jp.exit_command_wins("Book gains now. When it bounces, add more."), True)
check("the D224 image-buried caption still exits",
      jp.exit_command_wins("ITM +$420.00 — 12/2 · 15 Credit Spreads "
                           "Book gains"), True)

print("D239 — the bare K-form claim (the claim side)")
check("20K+", il.claims_in("20K+"), ["+$20K"])
check("up 20K today", il.claims_in("up 20K today"), ["$20K"])
check("nearly 4.5K", il.claims_in("nearly 4.5K"), ["$4.5K"])
check("decimal clause intact",
      il.split_clauses("we collected nearly 4.5K"),
      ["we collected nearly 4.5K"])
check("sentence dot still splits",
      il.split_clauses("book gains. take 35%"), ["book gains", "take 35%"])
check("350 per contract", il.claims_in("we won $350 per contract"), ["$350"])
check("35% again", il.claims_in("Take gains, 35% again"), ["+35%"])
check("entry credit is not a claim",
      il.claims_in("collect $880 for today"), [])

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
