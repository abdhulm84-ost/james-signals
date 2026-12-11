"""test_d197_expiry_anchor.py — the 0DTE credit spread keeps its stop on
the bench while the thesis is intact (D197).

Incident (2026-11-30): all three SPX 0DTE credit verticals (TL4786/4787/
TL4795) stopped on mark SPIKES (one doubled to 7.00 on a 5.32 stop) and
then settled at ZERO at the bell — SPX closed 7,332 below every short
strike. The stops left ~$1,680 of full-credit settles unclaimed. Rule:
the mark-stop stands down while the real spot keeps EVERY short strike
OTM (the thesis intact) — and runs normally the moment the spot crosses
one, on a bad print, or inside the bell window.

Run: python test_d197_expiry_anchor.py   (exit 0 = green)
"""
import datetime
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp          # noqa: E402

FAILS = []


def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)


CLOSES = []
jp.save_state = lambda st: None
jp.push = lambda t, s: None
jp.market_open_now = lambda: True   # D288 fixture: close-path checks are in-session
# D291 doctrine (2026-12-11): a PAST-DTE contract settles, it never closes
# (that gate was the storm) — the stop-fire fixtures run on a SAME-DAY 0DTE
# in-session, and the non-0DTE case uses a later expiry below.
jp.us_today = lambda: datetime.date(2026, 12, 4)
jp._session_closed_now = lambda: False
jp.ledger_row = lambda r: None
jp.time.sleep = lambda s: None
jp.spread_credit_mid = lambda *a, **k: 7.0
jp.spread_mark = lambda t: 7.0          # the spike that fired the stops
jp.us_session_for_today = lambda: datetime.date(2026, 12, 4)
jp._mins_to_bell = lambda: 120          # pinned — the bell window is far


class _FakeTradier:
    venue = "tradier"

    def close(self, t, limit_price=None, qty=None):
        CLOSES.append(t.get("id"))
        import james_exec as je
        return je.ExecResult(ok=True, venue="tradier", order_id="T1",
                             reason="stub")

    def place(self, rec):
        import james_exec as je
        return je.ExecResult(ok=True, venue="tradier", order_id="T2",
                             reason="stub")


jp._TRADIER = lambda: _FakeTradier()


def run(expiry="2026-12-04", legs=None, spot=7312.0):
    CLOSES.clear()
    jp._under_quote = lambda u: spot
    st = {"seen_msg": {}, "closed": {}, "alerts_today": 0, "shadow": {},
          "open": {"T1": {
              "id": "T1", "msg_id": "4787", "instrument": "SPXW",
              "direction": "short", "entry": 3.8, "stop": 5.32,
              "targets": [2.0], "expiry": expiry,
              "status": "open_tradier", "executor": "tradier", "qty": 1,
              "legs": legs if legs is not None else
              [[7340.0, "call", "sell"], [7350.0, "call", "buy"]]}}}
    jp.manage_once(st)
    return list(CLOSES)


# ---- 1. the incident shape: spike on an intact thesis -> HELD -------------
check("D197: mark 7.00 on a 5.32 stop, spot 7,312 < short 7,340 -> HELD",
      run(spot=7312.0) == [], str(CLOSES))

# ---- 2. the thesis broken: the spot crossed the short strike -> STOPS -----
check("D197: the spot crossed the short call (7,345) -> the stop fires",
      run(spot=7345.0) == ["T1"], str(CLOSES))

# ---- 3. a short put side: intact when the spot is ABOVE the strike --------
check("D197: a bull-put intact (spot 7,400 > short 7,400P... below) logic",
      run(legs=[[7350.0, "put", "sell"], [7340.0, "put", "buy"]],
          spot=7360.0) == [], str(CLOSES))
check("D197: the short put ITM (spot 7,330 < 7,350) -> the stop fires",
      run(legs=[[7350.0, "put", "sell"], [7340.0, "put", "buy"]],
          spot=7330.0) == ["T1"], str(CLOSES))

# ---- 4. fail-safes --------------------------------------------------------
check("D197: a debit spread keeps its stops (no anchor)",
      run(legs=[[7345.0, "put", "buy"], [7335.0, "put", "sell"]],
          spot=7312.0) == ["T1"], str(CLOSES))
check("D197: a non-0DTE keeps its stops (no anchor)",
      run(expiry="2026-12-18", spot=7312.0) == ["T1"], str(CLOSES))
check("D197: an implausible spot print -> the stop runs (fail-safe)",
      run(spot=99999.0) == ["T1"], str(CLOSES))
jp._mins_to_bell = lambda: 10           # the bell window
# D216 (2026-12-03) layers on top: the 7.00 spike on a 10-wide 0DTE is the
# very 11-30 incident class this file was written from — even in the bell
# window a mark above the spot-implied bound (2.50 at spot 7,312) must not
# fire. The window keeps its stops, but only on an EXPLICABLE mark.
check("D197+D216: the bell window holds the 7.00 gappy spike (the 11-30 class)",
      run(spot=7312.0) == [], str(CLOSES))
check("D197+D216: the bell window still fires on an explicable mark",
      run(spot=7346.0) == ["T1"], str(CLOSES))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
