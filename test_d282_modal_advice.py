"""test_d282_modal_advice.py — the modal-advice never exits (2026-12-11,
msg 5084 'Low risk traders can book gains' — the user: "both corresponding
to the claim but he took the trade").

D282: the verb behind can/could/may/might/should/would/will is the
GUIDANCE ('Low risk traders CAN book gains' = who may), never the
command. The bare imperative ('Pl book gains') carries no modal and still
exits. The unnamed advice would have closed the green book (the D67
class) — only the D243 market-shut window stopped it live.

Run: python test_d282_modal_advice.py   (exit 0 = green)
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


# the modal-advice forms: NO exit
for txt in ("Low risk traders can book gains",
            "we will book gains at 7400",
            "You could take profits when it runs",
            "Traders may trim at the target"):
    check(f"the modal advice never exits: {txt[:34]!r}",
          jp.exit_command_wins(txt) is False,
          str(jp.exit_command_wins(txt)))

# the imperative commands: the exit STAYS
for txt in ("Pl book gains on the rest",
            "Book gains now",
            "Take gains, 35% again",
            "1st target done\u2705"):
    check(f"the imperative still exits: {txt[:34]!r}",
          jp.exit_command_wins(txt) is True,
          str(jp.exit_command_wins(txt)))

# the mixed message: the live command sentence still governs (the D239)
check("a live command beside a modal still exits",
      jp.exit_command_wins("Book gains now. You can add later if it dips.") is True)

# the 5084 shape end-to-end at the predicate level
check("the 5084 advice is the claim class (the no-command narrative)",
      jp.exit_command_wins("Low risk traders can book gains") is False
      and jp.entry_language("Low risk traders can book gains") is False)

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)