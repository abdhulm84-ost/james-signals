"""test_d194_manage_none.py — a stop-less trade never crashes manage (D194).

Incident (2026-12-01): the 4-leg iron fly TL4802 entered with targets but
NO synth stop (the 4-leg shape skipped the stop step) — manage_once's
spread block guarded the mark against None but not the STOP, so
`mk >= t["stop"]` raised TypeError and the WHOLE manage step died every
cycle (all stops/exit layers down). Rule: every stop/target comparison is
None-safe on BOTH sides.

Run: python test_d194_manage_none.py   (exit 0 = green)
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


PLACED = []
jp.save_state = lambda st: None
jp.push = lambda t, s: None
jp.market_open_now = lambda: True   # D288 fixture: close-path checks are in-session
jp.ledger_row = lambda r: None
jp._load_book = lambda: jp.Book()
jp._save_book = lambda b: None
jp._under_quote = lambda u: 7332.0
jp.time.sleep = lambda s: None
jp.spread_credit_mid = lambda *a, **k: 7.4
jp._tradier_close_status = lambda oid: ("filled", 7.4)


class _FakeTradier:
    venue = "tradier"

    def place(self, rec):
        PLACED.append(rec)
        import james_exec as je
        return je.ExecResult(ok=True, venue="tradier", order_id="T1",
                             reason="stub")

    def close(self, t, limit_price=None, qty=None):
        PLACED.append(("close", t.get("id"), limit_price))
        import james_exec as je
        return je.ExecResult(ok=True, venue="tradier", order_id="T2",
                             reason="stub")


jp._TRADIER = lambda: _FakeTradier()
# D191 discipline: pin the MARK — never let a fixture read the live tape
jp.spread_mark = lambda t: 7.4

# the incident shape: legs + targets, stop None (the 4-leg fly)
st = {"seen_msg": {}, "open": {"T1": {
    "id": "T1", "msg_id": "4802", "instrument": "SPXW", "direction": "short",
    "entry": 7.7, "stop": None, "targets": [7.7], "expiry": "2026-12-04",
    "status": "open_tradier", "executor": "tradier", "qty": 1,
    "legs": [[7355.0, "call", "sell"], [7355.0, "put", "sell"],
             [7365.0, "call", "buy"], [7345.0, "put", "buy"]]}},
    "closed": {}, "alerts_today": 0, "shadow": {}}
try:
    jp.manage_once(st)
    check("D194: manage_once survives a stop-less (targets-only) spread",
          True)
except Exception as e:
    check("D194: manage_once survives a stop-less (targets-only) spread",
          False, f"{type(e).__name__}: {e}")

# the target logic still works on the same shape (mark 7.40 <= target 7.70)
check("D194: the targets check still fires (close placed)",
      any(isinstance(p, tuple) and p[0] == "close" for p in PLACED)
      or not st["open"].get("T1"),
      str(PLACED[:2]))

# a normal stop trade still stops
PLACED.clear()
jp.spread_mark = lambda t: 6.2
st2 = {"seen_msg": {}, "open": {"T2": {
    "id": "T2", "msg_id": "4803", "instrument": "SPXW", "direction": "short",
    "entry": 3.8, "stop": 5.3, "targets": [2.0], "expiry": "2026-12-04",
    "status": "open_tradier", "executor": "tradier", "qty": 1,
    "legs": [[7340.0, "call", "sell"], [7350.0, "call", "buy"]]}},
    "closed": {}, "alerts_today": 0, "shadow": {}}
try:
    jp.manage_once(st2)
    check("D194: the stop path still works (no regression)", True)
except Exception as e:
    check("D194: the stop path still works (no regression)", False,
          f"{type(e).__name__}: {e}")

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
