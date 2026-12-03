"""test_d224_clause_exit.py — the exit reads the caption past the image (D224).

The 2026-12-02 msg 4869: the image-merge buried the caption — 'ITM +$420.00
— 12/2 · 15 Credit Spreads Book gains' failed the whole-text imperative
while 'Book gains' alone passed. The exit now falls back to the CLAUSE
read and the imperative-verb segments, with both guards: a conditional/
advice prefix never becomes an exit, and the market-report tense
('closed at 7404.6') is a status, not a close.

Run: python test_d224_clause_exit.py   (exit 0 = green)
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp             # noqa: E402

FAILS = []
def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)

check("D224: the image-buried caption still exits",
      jp.exit_command_wins("ITM +$420.00 — 12/2 · 15 Credit Spreads Book gains") is True)
check("D224: the bare imperative stays an exit",
      jp.exit_command_wins("Book gains") is True)
check("D224: the recap is still not an exit",
      jp.exit_command_wins("If anyone missed booking gains, still it is in gains") is False)
check("D224: the full recap (the market report + the conditional) is not an exit",
      jp.exit_command_wins("SPX went all the way to 7493 n closed at 7404.6. "
                           "If anyone missed booking gains, still it is in gains") is False)
check("D224: the advice form is still not an exit",
      jp.exit_command_wins("we should book gains when it bounces") is False)
check("D224: the D196 idiom stays out",
      jp.exit_command_wins("nearly 40% up. Covered your monthly fee or more") is False)
check("D224: the pl-form is still an exit",
      jp.exit_command_wins("Pl book gains if still holding Bear calls") is True)
check("D224: the trim form is still an exit",
      jp.exit_command_wins("trim 80% on rut bear calls") is True)

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
