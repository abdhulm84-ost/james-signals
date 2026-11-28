"""test_d181_schedule_exit.py — venue-hours notes are not exits (D181).

msg 4756 (2026-11-27): 'Market closes at 12 CST otherwise, we would have
made lot more gains today' matched close + gains ACROSS two clauses and was
classified as an exit (the morning review's nit). The subject of the close
verb is the MARKET, not a position — schedule notes classify as narrative.

Run: python test_d181_schedule_exit.py   (exit 0 = green)
"""
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp          # noqa: E402

FAILS = []


def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)


check("D181: 'Market closes at 12 CST ... made lot more gains' is narrative",
      jp.non_entry_class("Market closes at 12 CST otherwise, we would have "
                         "made lot more gains today") == "narrative",
      jp.non_entry_class("Market closes at 12 CST otherwise, we would have "
                         "made lot more gains today"))
check("D181: 'markets closing early on November 27' is narrative",
      jp.non_entry_class("markets closing early on November 27") == "narrative",
      jp.non_entry_class("markets closing early on November 27"))
check("D181: 'the session closes at 13:00 ET' is narrative",
      jp.non_entry_class("the session closes at 13:00 ET today") == "narrative",
      jp.non_entry_class("the session closes at 13:00 ET today"))

# regressions: real commands still classify as commands
check("D181: 'pl book gains on bear calls' is still an exit",
      jp.non_entry_class("pl book gains on bear calls") == "exit",
      jp.non_entry_class("pl book gains on bear calls"))
check("D181: 'close it now' is still an exit",
      jp.non_entry_class("close it now") in ("exit",),
      jp.non_entry_class("close it now"))
check("D181: 'trim 80% on rut bear calls' is still a trim",
      jp.non_entry_class("trim 80% on rut bear calls") == "trim",
      jp.non_entry_class("trim 80% on rut bear calls"))
check("D181: the carve keys on the MARKET subject, not any 'closes'",
      not re.search(r"\b(?:market|markets|session|trading|hours)\b"
                    r"[^.]{0,40}\bclos", "spx closes at 7210 then we run"))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
