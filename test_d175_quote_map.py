"""test_d175_quote_map.py — RUT quotes route to BlackBull's US2000 (D175).

_UND_QUOTE sent RUTW/RUT to "RUT", which returns None from ALL three sources
(BlackBull's Russell symbol is US2000 — verified live: 2742.97) — so every
RUT guard ran blind: the ITM guard parked James's winning 4747 and the D160
replica entered 4709 with no spot at all.

Run: python test_d175_quote_map.py   (exit 0 = green)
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


check("D175: RUTW maps to BlackBull's US2000 (not the dead 'RUT')",
      jp._UND_QUOTE.get("RUTW") == "US2000",
      str(jp._UND_QUOTE.get("RUTW")))
check("D175: plain RUT maps too (the guard asks for both spellings)",
      jp._UND_QUOTE.get("RUT") == "US2000",
      str(jp._UND_QUOTE.get("RUT")))
check("D175: the working roots are untouched",
      jp._UND_QUOTE.get("SPXW") == "SPX500"
      and jp._UND_QUOTE.get("SPX") == "SPX500"
      and jp._UND_QUOTE.get("NDX") == "NAS100")
check("D175: RUTW stays an index root (the guards key off this)",
      "RUTW" in jp._INDEX_ROOTS and "RUT" in jp._INDEX_ROOTS)

# the D133 band is now shared by every guard (factored in D174)
check("D175: the shared band rejects the D133 incident shape",
      jp.bad_print_spot(7151.30, [2665.0]) is False)

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
