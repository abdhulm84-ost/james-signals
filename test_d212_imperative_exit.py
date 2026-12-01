"""test_d212_imperative_exit.py — a verb in a conditional is not an
exit (D212).

Incident (2026-12-01, msg 4841): "SPX went all the way to 7493 n closed
at 7404.6. If anyone missed booking gains, still it is in gains as we
collected around $530" — a post-close RECAP — classified EXIT because
"booking gains" sat inside the conditional. Harmless then (nothing
matched), but D209 (the mirror-cancel on exits) makes a false exit
dangerous. Rule: the exit verb must be IMPERATIVE — clause-initial or
'pl/please'-prefixed. A verb inside "if anyone missed booking" / "would
have taken" is narrative.

Run: python test_d212_imperative_exit.py   (exit 0 = green)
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


# ---- 1. the 4841 recap: NOT an exit --------------------------------------
check("D212: the recap ('If anyone missed booking gains…') is NOT an exit",
      jp.exit_command_wins(
          "SPX went all the way to 7493 n closed at 7404.6. If anyone "
          "missed booking gains, still it is in gains as we collected "
          "around $530") is False)
check("D212: the advice form ('we should book gains') is not an exit",
      jp.exit_command_wins("we should book gains when it bounces") is False)

# ---- 2. the real commands stay exits -------------------------------------
check("D212: 'Pl book gains if still holding…' is still an exit",
      jp.exit_command_wins(
          "SPX below 7318, Pl book gains if still holding Bear calls "
          "from last night") is True)
check("D212: ', Book gains' (clause-initial) is an exit",
      jp.exit_command_wins("SPX below 7400, Book gains") is True)
check("D212: bare 'Book gains' / 'Take gains' are exits",
      jp.exit_command_wins("Book gains") is True
      and jp.exit_command_wins("Take gains") is True)
check("D212: the trim form ('trim 80% on…') is an exit",
      jp.exit_command_wins("trim 80% on rut bear calls") is True)
check("D212: the D196 idiom stays a non-exit ('Covered your monthly fee')",
      jp.exit_command_wins(
          "nearly 40% up. Covered your monthly fee or more with 2 "
          "contracts") is False)

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
