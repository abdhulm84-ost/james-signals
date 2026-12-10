"""test_d279_tx_verify.py — the T-x direction verify (2026-12-10, the
user: "when dates approaches the system verifying the UW tape on
direction if it is does in correct way no issue or if possible exit with
less loss or minimal loss").

D279: the near-expiry ladder (the DTE <= 2). Confirmed direction -> hold
to settle. Not confirmed + under water -> the MINIMAL-LOSS exit. Not
confirmed + in profit -> the note (a winner is never cut). Unknown tape +
under water -> the hard line (the exit — my addition: no time is left).
One decision per position per session day.

Run: python test_d279_tx_verify.py   (exit 0 = green)
"""
import datetime
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp                     # noqa: E402
import entry_confidence as ec               # noqa: E402

FAILS = []
ROWS = []
PUSHES = []
CLOSED = []


def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)


jp.CFG["tx_verify_enabled"] = True
jp.us_session_for_today = lambda: datetime.date(2026, 12, 10)
jp.ledger_row = lambda r: ROWS.append(r)
jp.push = lambda t, s: PUSHES.append(t)
jp.close_trade = lambda t, mark, reason, st=None: (
    CLOSED.append(reason) or t.update(status="closed"))
ec._budget_take = lambda: True
ec.flow_side = lambda under: ("BULLISH", "test", 1)


def _t(**kw):
    base = {"id": "T1", "instrument": "AMD", "status": "open_tradier",
            "direction": "short", "entry": 2.53, "expiry": "2026-12-11",
            "opt_underlying": "AMD",
            "legs": [[440.0, "put", "sell"], [435.0, "put", "buy"]]}
    base.update(kw)
    return base


def run(t, mark):
    ROWS.clear()
    PUSHES.clear()
    CLOSED.clear()
    jp.spread_mark = lambda x: mark
    st = {"open": {"T1": t}}
    ec.tx_verify_pass(st)
    return st


# (1) the direction CONFIRMS (the bull put + BULLISH tape) -> hold to settle
t = _t()
run(t, 2.0)                                  # in profit (the mark below entry)
check("the confirmed direction HOLDS to settle",
      any(r.get("event") == "TXVERIFY" for r in ROWS) and not CLOSED,
      str([(r.get("event")) for r in ROWS]))
check("the hold is announced",
      any("holding to settle" in p for p in PUSHES), str(PUSHES)[:120])

# (2) the direction NOT confirmed + under water -> the minimal-loss exit
ec.flow_side = lambda under: ("BEARISH", "test", 1)
t = _t()
run(t, 3.2)                                  # under water (the mark above entry)
check("the unconfirmed loser EXITS at the minimal loss",
      any(r.get("event") == "TXEXIT" for r in ROWS) and bool(CLOSED),
      str([(r.get("event")) for r in ROWS]))
check("the exit names the minimal-loss rule",
      CLOSED and "D279" in CLOSED[0], str(CLOSED))

# (3) the direction NOT confirmed but WINNING -> the note only
t = _t()
run(t, 2.0)                                  # in profit
check("the unconfirmed WINNER is never cut",
      not CLOSED and (t.get("flow_notes") or []),
      f"closed={CLOSED} notes={t.get('flow_notes')}")

# (4) the UNKNOWN tape + under water -> the hard line (the exit)
ec.flow_side = lambda under: (None, "test", 1)
t = _t()
run(t, 3.2)
check("the unknown tape + underwater = the T-x hard line exit",
      bool(CLOSED), str(CLOSED))

# (5) the runway class (the DTE > 2) is untouched by the T-x pass
ec.flow_side = lambda under: ("BEARISH", "test", 1)
t = _t(expiry="2026-12-18")
run(t, 3.2)
check("the runway stretch is governed by the D154 pass, not the T-x",
      not CLOSED and not ROWS, str([(r.get("event")) for r in ROWS]))

# (6) the idempotence — one decision per position per day
t = _t()
run(t, 3.2)
_n = len(CLOSED)
jp.spread_mark = lambda x: 3.2
ec.tx_verify_pass({"open": {"T1": t}})
check("one decision per position per session day",
      len(CLOSED) == _n, str(CLOSED))

# (7) D286: the min-hold — the fresh entry's noise never exits (the AVGO
#     autopsy: the T-x exited 1 min after entry at -110 on mark noise)
import time as _t2
_t_fresh = _t(entry=15.25, opened=_t2.strftime("%Y-%m-%d %H:%M:%S",
                                  _t2.localtime(_t2.time() - 120)))  # 2 min
ec.flow_side = lambda under: ("BEARISH", "test", 1)
run(_t_fresh, 14.15)   # the AVGO shape: entry 15.25, mark -7%
check("the fresh entry's in-band loss HOLDS (the D286 min-hold)",
      not CLOSED and not [r for r in ROWS if r.get("event") == "TXEXIT"],
      str([(r.get("event")) for r in ROWS]))

# (8) the escape hatch: the fresh entry's -40%+ loss still exits now
_t_deep = _t(entry=15.25, opened=_t2.strftime("%Y-%m-%d %H:%M:%S",
                                 _t2.localtime(_t2.time() - 120)))
run(_t_deep, 24.0)    # the deep loss (the long marked up >40% over entry)
check("the fresh entry's deep loss escapes immediately",
      bool(CLOSED), str(CLOSED))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)