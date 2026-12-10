"""test_d283_situational_judge.py — the situational judge (2026-12-11,
the user: "his english verbs mostly situational so our pipe we need to
understand his comments based on the screenshots or messages of positions
... like how you understand my commands in english").

D283: the LLM reads his message WITH the position context and classifies
it in plain English (the advice/command/claim/plan + the intent). The
verdict arbitrates the modal class; the deterministic gates still govern
every order and the failure keeps the regex verdict (the safe side).

Run: python test_d283_situational_judge.py   (exit 0 = green)
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp                     # noqa: E402

_REAL_SITUATION_READ = jp.situation_read    # save before the stubs
FAILS = []


def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)


TXT = "Low risk traders can book gains"

# (1) the judge says ADVICE -> the no-exit (the regex agrees)
jp.situation_read = lambda *a, **k: {"kind": "advice", "intent": "hold",
                                     "target": "SPXW", "note": "guidance"}
check("the judge's ADVICE verdict keeps the no-exit",
      jp.exit_command_wins(TXT) is False, str(jp.exit_command_wins(TXT)))

# (2) the judge says COMMAND -> the exit proceeds (the judge overrides
#     the regex guess — the situational read is the authority)
jp.situation_read = lambda *a, **k: {"kind": "command", "intent": "exit",
                                     "target": "SPXW", "note": "the book now"}
check("the judge's COMMAND verdict lets the exit run",
      jp.exit_command_wins(TXT) is True, str(jp.exit_command_wins(TXT)))

# (3) the judge fails -> the regex fallback (the safe side: the advice)
jp.situation_read = lambda *a, **k: None
check("the judge failure keeps the regex verdict (the safe side)",
      jp.exit_command_wins(TXT) is False, str(jp.exit_command_wins(TXT)))

# (4) the deterministic commands are untouched by the judge
jp.situation_read = lambda *a, **k: {"kind": "advice", "intent": "hold"}
check("the bare imperative still exits (no judge needed)",
      jp.exit_command_wins("Pl book gains on the rest") is True)
check("the D227 scope command still exits",
      jp.exit_command_wins("all can book gains now") is True)

# (5) the real judge's fail-closed: the transport failure -> None
jp.situation_read = _REAL_SITUATION_READ
_orig_run = jp.subprocess.run
jp.subprocess.run = lambda *a, **k: (_ for _ in ()).throw(OSError("down"))
jp._SIT_CACHE.clear()
got = jp.situation_read("test memo", None, "TL1 SPXW qty=1")
check("the judge's transport failure returns None (the fail-closed)",
      got is None, str(got))
jp.subprocess.run = _orig_run

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)