"""test_d166_image_credit.py — image credits get the same mid-repair as text (D166).

Incident (2026-11-26, msg 4685): a ticket screenshot misread the credit as
0.2 against a chain mid of ~8.2 — and rode through untouched, because the
premium-guard repair only ran when the TEXT carried a credit (tcredit was
None on image-only messages). The advisor flagged the drift ("market 8.2 vs
his 0.2") but is advisory. Fix: whichever credit is in effect (text OR
image) gets the >25%-drift repair to the chain mid.

Run: python test_d166_image_credit.py   (exit 0 = green)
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


PLACED, PUSHES, LEDGER = [], [], []
jp.save_state = lambda st: None
jp.push = lambda t, s: PUSHES.append(t)
jp.ledger_row = lambda r: LEDGER.append(r)
jp._load_book = lambda: jp.Book()
jp._save_book = lambda b: None
jp._under_quote = lambda u: 7230.0
jp.spread_credit_mid = lambda *a, **k: 8.2
jp._tradier_close_status = lambda oid: ("filled", 8.2)
jp.time.sleep = lambda s: None
# D40/D146 clock-pin: the incident's ticket PRINTS "11/27" and the fixtures
# must see it as the next session — pin the US clock to the incident date so
# the printed date stays future. The session reads OPEN: the 'for today'
# case models an in-session arrival (D238 parks the 0DTE only after the bell).
jp.us_today = lambda: __import__("datetime").date(2026, 11, 26)
jp.us_session_for_today = lambda: __import__("datetime").date(2026, 11, 26)
jp.market_open_now = lambda: True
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

TICKET = ("SELL TO OPEN 1 SPXW 7225.000 C 11/27 "
          "BUY TO OPEN 1 SPXW 7240.000 C 11/27")


def _norm(entry):
    return {"instrument": "SPXW", "direction": "short", "entry": entry,
            "spread": {"type": "credit", "legs": [
                {"action": "sell", "strike": 7225.0, "right": "call"},
                {"action": "buy", "strike": 7240.0, "right": "call"}]},
            "message_on_image": TICKET,
            "confidence": 60, "horizon": "intraday", "rationale": "t"}


def st():
    return {"seen_msg": {}, "open": {}, "closed": {}, "alerts_today": 0,
            "shadow": {}}


# ---- 1. the incident: image credit 0.2 vs mid 8.2 -> repaired -------------
PLACED.clear(); PUSHES.clear(); LEDGER.clear()
jp.open_multileg_tradier(_norm(0.2), "", "9901", st())
check("D166: the 4685 misread is repaired to the chain mid",
      len(PLACED) == 1 and abs(float(PLACED[0].credit) - 8.2) < 1e-9,
      str([p.credit for p in PLACED]))
check("D166: the repair is loud (CREDITFIX row + push)",
      any(r.get("event") == "CREDITFIX" for r in LEDGER)
      and any("CREDIT REPAIRED" in p for p in PUSHES),
      str((LEDGER[-1:], PUSHES[:1])))

# ---- 2. within 25% of the mid -> untouched --------------------------------
PLACED.clear(); PUSHES.clear(); LEDGER.clear()
jp.open_multileg_tradier(_norm(8.0), "", "9902", st())
check("D166: a plausible image credit is left alone",
      len(PLACED) == 1 and abs(float(PLACED[0].credit) - 8.0) < 1e-9
      and not any(r.get("event") == "CREDITFIX" for r in LEDGER),
      str([p.credit for p in PLACED]))

# ---- 3. text credits still repair (regression) ----------------------------
PLACED.clear(); PUSHES.clear(); LEDGER.clear()
jp.open_multileg_tradier(
    {"instrument": "SPX", "direction": "short", "entry": 1.0,
     "spread": {"type": "credit", "legs": [
         {"action": "sell", "strike": 7225.0, "right": "call"},
         {"action": "buy", "strike": 7240.0, "right": "call"}]}},
    "Sell SPX 7225C n Buy 7240C n collect $10 for today", "9903", st())
# D199 (2026-12-01): the OLD expectation ("text credits repair to the mid")
# is the market-cross policy that cost 4795 (his 9.45 rebased to the 6.20
# market, filled 34% below his ask). The policy is now: a TEXT credit is HIS
# words (the order rests at HIS price, fill-or-nothing); the mid-repair
# serves IMAGE misreads only (the D166 original class).
check("D199: text credits keep HIS price (no mid-repair)",
      len(PLACED) == 1 and abs(float(PLACED[0].credit) - 8.2) >= 1e-9,
      str([p.credit for p in PLACED]))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
