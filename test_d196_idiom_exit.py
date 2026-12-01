"""test_d196_idiom_exit.py — 'covered your fee' never exits (D196).

Incident (2026-11-30, msg 4781): "If anyone holding Bear calls of SPX from
last night, nearly 40% up. Covered your monthly fee or more with 2
contracts." — a CLAIM. The exit classifier read "Covered" as a cover
command and routed it to the exit engine (harmless: nothing matched; with
an SPX bear open it would have closed on a figure of speech). Rule: the
cover verb's fee/cost idiom never counts as a trade verb — anywhere the
verb list is used (the exit gate, the % status rule, the mental lane).

Run: python test_d196_idiom_exit.py   (exit 0 = green)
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


IDIOM = ("If anyone holding Bear calls of SPX from last night, nearly "
         "40% up. Covered your monthly fee or more with 2 contracts.")

# ---- 1. the idiom never counts as a verb ----------------------------------
check("D196: 'Covered your monthly fee' is not a trade verb",
      jp.ACTION_VERB.search(IDIOM) is None, str(jp.ACTION_VERB.search(IDIOM)))
check("D196: 'covered my costs' / 'the subscription' also excluded",
      jp.ACTION_VERB.search("the gains covered my costs this month") is None
      and jp.ACTION_VERB.search("it covered the subscription twice over") is None)

# ---- 2. real cover/close verbs still fire ---------------------------------
check("D196: a real 'covered at 5.5' still fires",
      jp.ACTION_VERB.search("covered at 5.5") is not None)
check("D196: 'all covered' still fires",
      jp.ACTION_VERB.search("all covered") is not None)
check("D196: the rest of the verb list is untouched",
      jp.ACTION_VERB.search("Pl book gains on SPX Bear calls") is not None
      and jp.ACTION_VERB.search("trim 80% on rut bear calls") is not None
      and jp.ACTION_VERB.search("exit now") is not None)

# ---- 3. the claim classifies as a claim, not an exit ----------------------
check("D196: the msg-4781 claim keeps its % (the claim class sees it)",
      jp.status_report_text(IDIOM) is True, str(jp.status_report_text(IDIOM)))
check("D196: a real exit still reads as not-a-status",
      jp.status_report_text("Pl book gains on SPX Bear calls") is False)

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
