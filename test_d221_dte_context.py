"""test_d221_dte_context.py — the in-session context resolves the date.

User 2026-12-03 ("build them"): his bare 'collect $390-395' class (msg
4863 — he filled 15 @ 3.95 and won the full credit at the 7,404.2 settle)
died in the D206 park. D221: an unstated-date call that lands INSIDE the
live session, with no 'tomorrow/next' wording, trades as TODAY's 0DTE —
the wrong-contract tail (the TL4567 multi-day guess) is bounded to one
evening. The band/credit/3-lot gates run behind it.

Run: python test_d221_dte_context.py   (exit 0 = green)
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp             # noqa: E402

FAILS = []
def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)

jp.save_state = lambda st: None
TXT = "Sell 7410C n Buy 7425C n collect around $390 to $395"

jp.market_open_now = lambda: True
check("D221: the in-session unstated call resolves to today's 0DTE",
      jp._dte_context_ok(TXT, "4863") is True)
check("D221: 'tomorrow' wording refuses the context",
      jp._dte_context_ok("Sell 7410C n Buy 7425C n collect $390 for tomorrow", "x") is False)
check("D221: a stated short date refuses the context",
      jp._dte_context_ok("Sell 7410C n Buy 7425C n collect $390 for 12/4", "x") is False)
jp.market_open_now = lambda: False
check("D221: outside the session the park stands (the market shut)",
      jp._dte_context_ok(TXT, "4863") is False)
jp.market_open_now = lambda: True
jp.CFG["dte_by_context"] = False
check("D221: the off-switch keeps the D206 park",
      jp._dte_context_ok(TXT, "4863") is False)
jp.CFG["dte_by_context"] = True

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
