"""test_d206_expiry_park.py — a guessed expiry never trades (D206)
and a level typo never becomes a target (D207).

Incident (2026-12-01, msg 4827): "Sell 7380C n Buy 7395C n collect $460
to $470" carried NO date — the next-Friday guess said 12/4 while his
position shot showed 12/1. The wrong-guard parked that one before the
guess mattered, but TL4567 rode a guessed contract to -$700 once. Rule:
a wrong trade is worse than a missed one — the no-date entry PARKS.

D207: the same plan's S2 typo ("$269800") must never become a ladder
target (the parse's 5-digit cap truncates the 10x class; the family
filter kills gross outliers).

Run: python test_d206_expiry_park.py   (exit 0 = green)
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


# ---- 1. D206: the no-date entry parks (both doors) ------------------------
PLACED, LEDGER, PUSHES = [], [], []
jp.save_state = lambda st: None
# D40 clock-pin: the D221 context-expiry must not leak in —
# this file proves the PARK path, so the session reads shut.
jp.market_open_now = lambda: False
jp.push = lambda t, s: PUSHES.append(t)
jp.ledger_row = lambda r: LEDGER.append(r)
jp._load_book = lambda: jp.Book()
jp._save_book = lambda b: None
jp._under_quote = lambda u: 7312.0
jp.spread_credit_mid = lambda *a, **k: 6.2
jp._tradier_close_status = lambda oid: ("filled", 6.2)
jp.time.sleep = lambda s: None
jp.us_session_for_today = lambda: datetime.date(2026, 12, 1)
jp.us_today = lambda: datetime.date(2026, 12, 1)
import entry_confidence as _ec
_ec.advise = lambda *a, **k: {}


class _FakeTradier:
    venue = "tradier"

    def place(self, rec):
        PLACED.append(rec)
        import james_exec as je
        return je.ExecResult(ok=True, venue="tradier", order_id="T1",
                             reason="stub")


jp._TRADIER = lambda: _FakeTradier()

LEGS = {"type": "credit", "legs": [
    {"action": "sell", "strike": 7380.0, "right": "call"},
    {"action": "buy", "strike": 7395.0, "right": "call"}]}


def door(norm_extra, text):
    PLACED.clear(); LEDGER.clear(); PUSHES.clear()
    st = {"seen_msg": {}, "open": {}, "closed": {}, "alerts_today": 0,
          "shadow": {}}
    base = {"instrument": "SPXW", "direction": "short", "entry": 4.85,
            "spread": dict(LEGS)}
    base.update(norm_extra)
    jp.open_multileg_tradier(base, text, "9980", st)
    return list(PLACED), list(LEDGER)


pl, led = door({}, "Sell 7380C n Buy 7395C n collect $460 to $470")
check("D206: the no-date multileg entry PARKS (no order)",
      not pl and any("D206" in str(r.get("reason", "")) for r in led),
      str((len(pl), [r.get("event") for r in led])))

pl, led = door({}, "Sell 7380C n Buy 7395C n collect $460 to $470 for 12/1")
check("D206: a dated entry still trades",
      len(pl) == 1, str((len(pl), [r.get("event") for r in led])))

pl, led = door({"expiry": "2026-12-01"}, "Sell 7380C n Buy 7395C n collect $460")
check("D206: an image-dated entry trades (the shot's date is evidence)",
      len(pl) == 1, str((len(pl), [r.get("event") for r in led])))

# ---- 2. D207: the level-typo family filter --------------------------------
bp = jp.text_bracket("Nasdaq 100: S1:$27060 S2:$269800 S3:$26900 "
                     "R1:$27400 R2:$27480 R3:$27580 "
                     "View: bearish below $27150 bullish above $27330")
sr = (bp or {}).get("sr") or {}
check("D207: the 10x typo never becomes a ladder level",
      all(float(v) < 100000 for v in sr.values()), str(sr))
bp2 = jp.text_bracket("S1: 27060 S2: 99999 S3: 26900 "
                      "View: bearish below 27150 bullish above 27330")
sr2 = (bp2 or {}).get("sr") or {}
check("D207: a gross outlier is dropped from the ladder",
      all(float(v) < 30000 for v in sr2.values()), str(sr2))
check("D207: the real levels survive",
      sr2.get("S1") == 27060.0 and sr2.get("S3") == 26900.0, str(sr2))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
