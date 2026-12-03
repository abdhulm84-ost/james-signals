"""test_d229_typo_date.py — his month typos snap to the session (D229).

Msg 4882: 'for 11/3' posted on Dec 3 — his 15 lots filled 9.30 on the
12/03 0DTE and won +$1,800 while we rode a 2027 LEAPS. The day NAMES the
session: '11/3' on the 3rd = the month was the typo. Rules: the M/D form,
the past month only, the day names today/tomorrow, in-session only — and
the 4889 guard fix ('If online book gains' is a live conditional exit,
not a report).

Run: python test_d229_typo_date.py   (exit 0 = green)
"""
import datetime as dt
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp             # noqa: E402

FAILS = []
def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)

jp.us_session_for_today = lambda: dt.date(2026, 12, 3)
jp.market_open_now = lambda: True

check("D229: '11/3' on Dec 3 snaps to 2026-12-03 (the 4882 class)",
      jp._snap_typo_date("collect $930 to 940 for 11/3") == "2026-12-03")
check("D229: the day naming tomorrow snaps to tomorrow",
      jp._snap_typo_date("collect $400 for 11/4") == "2026-12-04")
check("D229: a non-matching day does not snap",
      jp._snap_typo_date("collect $400 for 11/5") is None)
check("D229: the current month is not a typo",
      jp._snap_typo_date("collect $400 for 12/20") is None)
jp.market_open_now = lambda: False
check("D229: outside the session nothing snaps",
      jp._snap_typo_date("collect $400 for 11/3") is None)
jp.market_open_now = lambda: True

check("D229: 'If online book gains' is a live conditional EXIT (the 4889 fix)",
      jp.exit_command_wins("If online book gains. We can wait for pull back "
                           "to enter again") is True)
check("D229: the recap stays a non-exit",
      jp.exit_command_wins("If anyone missed booking gains, still it is "
                           "in gains") is False)
check("D229: the advice stays a non-exit",
      jp.exit_command_wins("we should book gains when it bounces") is False)

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
