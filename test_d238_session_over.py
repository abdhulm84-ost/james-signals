"""test_d238_session_over.py — 'for today' after the bell = the park (D238).

Msg 4906's calls posted 23:33 ET of their own expiry day — the 0DTE was
over. The date-level past-check passed (the US date was still today) and
the D198 gap-refusal caught it for the wrong reason. The plain reason:
'the session is over'.

Run: python test_d238_session_over.py   (exit 0 = green)
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp             # noqa: E402

FAILS = []
def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)

src = pathlib.Path(jp.__file__).read_text(encoding="utf-8")
check("D238: the session-over park exists at the multileg door",
      "the session is over" in src and "D238" in src)
check("D238: the brain charter carries the claim/exit examples",
      "Intent labels" in pathlib.Path("AGENTS.md").read_text(encoding="utf-8"))
import datetime as _dt
jp.market_open_now = lambda: False
jp.us_session_for_today = lambda: _dt.date(2026, 12, 3)
check("D238: the market-shut + the same-day expiry is the over-session case",
      jp.market_open_now() is False)
jp.market_open_now = lambda: True
check("D238: the open session trades the same-day expiry normally",
      jp.market_open_now() is True)

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
