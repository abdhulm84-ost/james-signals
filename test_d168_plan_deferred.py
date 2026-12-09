"""test_d168_plan_deferred.py — a PLAN for a later window is not an entry (D168).

Incident (2026-11-26, msg 4698): "Nice drop on spx, we can make nice gains on
40/60 bear calls this evening" — a PLAN. The "40/60" shorthand parsed as legs
and the door tried to open on a holiday (the venue rejected it; a normal day
would have taken the false entry). Rule: a deferral ('this evening', 'wait
until X') WITHOUT a trade command = a plan: record it, never order. His
expiry forms ('for today/tonight') are not deferrals; a real command always
wins; the immediate-commentary contract (3284: 'we should make gains with
bot' + card legs) is not a plan either — but since D206 it still needs a
VISIBLE date: a date-less card parks at the date gate, never a guessed
contract.

Run: python test_d168_plan_deferred.py   (exit 0 = green)
"""
import datetime
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp          # noqa: E402
# D146: pin the US clock — the fixtures say "for 11/27"; once the real US
# date rolls past 11/27 the expiry gate parks every entry ("already past").
jp.us_today = lambda: datetime.date(2026, 11, 27)
# D40 clock-pin family: the session reads OPEN — the 11/27 commands model an
# in-session arrival (D238 parks the 0DTE only after the bell). The D206
# case below flips it shut so the date-less park is what fires.
jp.market_open_now = lambda: True

FAILS = []


def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)


# ---- 1. the predicate ------------------------------------------------------
check("D168: 'this evening' is a deferral",
      jp.plan_deferred("we can make nice gains on 40/60 bear calls this evening"))
check("D168: 'wait until' is a deferral",
      jp.plan_deferred("we will wait until Friday to book gains"))
check("D168: 'for tonight' (his expiry form) is NOT a deferral",
      jp.plan_deferred("collect $400 for tonight") is False)
check("D168: an immediate commentary is NOT a deferral (the 3284 contract)",
      jp.plan_deferred("we should make gains with both") is False)

# ---- 2. the order door: the 4698 incident ---------------------------------
import types
LC = []
_fake_lc = types.ModuleType("trade_lifecycle")
_fake_lc.comment_lifecycle = lambda *a, **k: LC.append(a)
sys.modules["trade_lifecycle"] = _fake_lc

PLACED, LEDGER = [], []
jp.save_state = lambda st: None
jp.push = lambda t, s: None
jp.ledger_row = lambda r: LEDGER.append(r)
jp._load_book = lambda: jp.Book()
jp._save_book = lambda b: None
jp._under_quote = lambda u: 7220.0
jp.spread_credit_mid = lambda *a, **k: 4.3
jp._tradier_close_status = lambda oid: ("filled", 4.3)
jp.time.sleep = lambda s: None
try:
    import entry_confidence as _ec
    _ec.advise = lambda *a, **k: {}
except Exception:
    pass


class _FakeTradier:
    venue = "tradier"

    def place(self, rec):
        PLACED.append(rec)
        import james_exec as je
        return je.ExecResult(ok=True, venue="tradier", order_id="T1",
                             reason="stub")


jp._TRADIER = lambda: _FakeTradier()


def _st():
    return {"seen_msg": {}, "open": {}, "closed": {}, "alerts_today": 0,
            "shadow": {}}


NORM = {"instrument": "SPXW", "direction": "short", "entry": 5.0,
        "spread": {"type": "credit", "legs": [
            {"action": "sell", "strike": 7240.0, "right": "call"},
            {"action": "buy", "strike": 7260.0, "right": "call"}]},
        "confidence": 60, "horizon": "intraday", "rationale": "t"}

jp.open_multileg_tradier(
    dict(NORM),
    "Nice drop on spx, we can make nice gains on 40/60 bear calls this evening",
    "9901", _st())
check("D168: the 4698 plan never reaches the venue",
      not PLACED and any(r.get("event") == "PLAN" and "D168" in str(r.get("reason"))
                         for r in LEDGER),
      str((len(PLACED), LEDGER[-1:])))
check("D168: it falls as NARRATIVE with a lifecycle thread",
      len(LC) == 1 and "plan:" in str(LC[0]), str(LC))

# ---- 1b. the classify routes plans to the narrative branch ----------------
src = (pathlib.Path(__file__).parent / "james_pipe.py").read_text(
    encoding="utf-8")
check("D168: the classify gate routes plan-deferrals to the non-entry branch",
      "or (plan_deferred(text) and not entry_language(text))" in src)

# ---- 3. a real command still places ---------------------------------------
PLACED.clear(); LEDGER.clear()
jp.open_multileg_tradier(
    dict(NORM),
    "Sell SPX 7240C n Buy 7260C n collect $500 for 11/27", "9902", _st())
check("D168: a commanded entry still places",
      len(PLACED) == 1, str((len(PLACED), LEDGER[-1:])))

# ---- 4. a command with an expiry-form word still places --------------------
PLACED.clear(); LEDGER.clear()
jp.open_multileg_tradier(
    dict(NORM),
    "Sell SPX 7240C n Buy 7260C n collect $500 for tonight", "9903", _st())
check("D168: 'collect ... for tonight' (expiry form) still places",
      len(PLACED) == 1, str((len(PLACED), LEDGER[-1:])))

# ---- 5. the 3284 immediate-commentary contract (no deferral) --------------
# D206 doctrine: the commentary is NOT a deferral (it passes the D168 gate
# and reaches the door) but it names no date — the entry PARKS at the date
# gate, never on a guessed contract. The session reads shut here so the
# D221 in-session context cannot date it instead.
jp.market_open_now = lambda: False
PLACED.clear(); LEDGER.clear()
jp.open_multileg_tradier(
    dict(NORM),
    "SPX moved over 7665+ and we should make gains with both", "9904", _st())
check("D206: date-less card parks, never a guessed contract",
      not PLACED and any(r.get("event") == "EXPIRY_GUESS" for r in LEDGER),
      str((len(PLACED), [(r.get("event"), r.get("reason")) for r in LEDGER[-1:]])))
check("D168: the park is the DATE gate, not the plan gate",
      not any(r.get("event") == "PLAN" for r in LEDGER),
      str([r.get("event") for r in LEDGER]))
jp.market_open_now = lambda: True

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
