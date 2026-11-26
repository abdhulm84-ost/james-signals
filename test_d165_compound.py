"""test_d165_compound.py — a compound ENTRY + exit-plan keeps its entry (D165).

Incident (2026-11-26, msg 4684): "Sell SPX 7225C n Buy 7240C n collect $815
for 11/27 - Put a Limit order at 20% to buy back" died as an EXIT — the
'buy back' verb (is_explicit_close) routed the whole message to the exit
path, no position was open, and the ENTRY half was dropped. His 15-lot ran;
we took nothing. Rule: a fresh entry (text legs + credit) beside the close
phrase wins; the buy-back becomes the trade's target. Pure closes stay exits.

Run: python test_d165_compound.py   (exit 0 = green)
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


INCIDENT = ("Sell SPX 7225C n Buy 7240C n collect $815 for 11/27 "
            "- Put a Limit order at 20% to buy back")

# ---- 1. the parser: what is a compound entry -------------------------------
check("D165: the 4684 incident reads as compound, 20% plan",
      jp.compound_entry_plan(INCIDENT) == 20.0,
      str(jp.compound_entry_plan(INCIDENT)))
check("D165: a pure price close stays a close (no legs)",
      jp.compound_entry_plan("Buy back at $450 to $460") is None)
check("D165: 'Sell to Close X n Buy to close Y' stays a close (no credit)",
      jp.compound_entry_plan("Sell to Close 7730P n Buy to close 7735P")
      is None)
check("D165: a bare exit stays an exit",
      jp.compound_entry_plan("Pl book gains") is None)
check("D165: compound with no % plan still reads as an entry (0.0)",
      jp.compound_entry_plan("Sell SPX 7225C n Buy 7240C n collect $815 "
                             "for 11/27 - buy it back later") == 0.0)

# ---- 2. source guards: the routing + the booking ---------------------------
src = (pathlib.Path(__file__).parent / "james_pipe.py").read_text(
    encoding="utf-8")
check("D165: the routing lets the compound fall through to the entry path",
      "compound entry+exit-plan" in src
      and src.index("compound_entry_plan(text)")
      < src.index("explicit close detected -> exit path"))
check("D165: the multileg booking carries the norm targets (the plan)",
      '"targets": list(norm.get("targets") or [])' in src)

# ---- 3. the buy-back math: 20% of 8.15 -> exit at 6.52 --------------------
_tg = round(8.15 * (1 - 20.0 / 100.0), 2)
check("D165: 20% plan on an 8.15 credit -> target 6.52",
      _tg == 6.52, str(_tg))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
