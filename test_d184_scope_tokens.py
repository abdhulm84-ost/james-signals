"""test_d184_scope_tokens.py — bogus brain tickers must not scope exits (D184).

msg 4756 (2026-11-27): "Market closes at 12 CST ..." — the brain labelled
the instrument "CST" and the exit scope became {CST} -> "no open position
in CST" (a nonsense scope that also SHADOWS the family fallback). The clock
tokens join _TICK_STOP and the brain's instrument is filtered through it;
2-letter forms stay out (ET = Energy Transfer, AM = Antero, PM = Philip
Morris — real tickers we must never deny).

Run: python test_d184_scope_tokens.py   (exit 0 = green)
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


# ---- 1. the stoplist ------------------------------------------------------
for tok in ("CST", "EST", "UTC", "PST", "EDT", "DST"):
    check(f"D184: {tok} is in the stoplist", tok in jp._TICK_STOP)
for tok in ("ET", "AM", "PM", "CT"):
    check(f"D184: {tok} stays OUT (a real ticker)", tok not in jp._TICK_STOP)

check("D184: the family-form scope still finds real tickers",
      "QQQ" in jp.scope_instruments("book gains on QQQ Bear calls"),
      str(jp.scope_instruments("book gains on QQQ Bear calls")))

# ---- 2. the exit scope drops the brain's bogus label ----------------------
# The REAL handle_exit_update runs here (an empty book = nothing to close,
# so the scope's refusal is the only possible outcome).
PUSHES, ROWS = [], []
jp.save_state = lambda st: None
jp.push = lambda t, s: PUSHES.append(t)
jp.ledger_row = lambda r: ROWS.append(r)
jp.park_signal = lambda c, m, t, w: None
jp._listed = lambda *a: (True, False, None)
jp.spread_credit_mid = lambda u, e, l: None
jp._under_quote = lambda u: 7242.0

jp.hermes_parse = lambda t, photo=None: {
    "instrument": "CST", "direction": "short", "action": "exit",
    "entry": None, "stop": None, "targets": [], "confidence": 50,
    "horizon": "", "rationale": "x", "trim": None,
    "spread": None, "option": None}
jp.process_message("book gains now", "9840", 0, None,
                   {"seen_msg": {}, "open": {}, "closed": {},
                    "alerts_today": 0})

check("D184: the exit runs (the verb passes D183) but the bogus ticker "
      "never becomes the scope",
      any("AMBIGUOUS" in p for p in PUSHES)
      and not any("in CST" in p for p in PUSHES),
      str(PUSHES[:1]))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
