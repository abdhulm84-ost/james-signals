"""test_d193_status_entry.py — a loss report never opens a trade (D193).

Incident (2026-11-30, msg 4809 -> TL4809): his "Small loss on 7335/7350
Bear calls — position closed at loss" was a LOSS REPORT — and the parser
opened a trade from it (ENTER 100) with a GUESSED expiry (12/04 fallback).
Cause: the text names the leg strikes (7335/7350), so the card legs
survived the text-first guard and the _intent gate never ran. Rule (the
D134 doctrine, extended): a STATUS's geometry never becomes an entry —
even when the text names the strikes — unless a real entry call (verb/
ticket) is present.

Run: python test_d193_status_entry.py   (exit 0 = green)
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


CARD = {"instrument": "SPX500", "direction": "short", "action": "entry",
        "entry": 8.8,
        "spread": {"type": "credit", "legs": [
            {"action": "sell", "strike": 7335.0, "right": "call"},
            {"action": "buy", "strike": 7350.0, "right": "call"}]}}


def spread_of(text, card=None):
    import copy
    try:
        ok, why, norm = jp.validate_card(copy.deepcopy(card or CARD), text)
    except Exception as e:
        return f"ERR {type(e).__name__}: {e}"
    return norm.get("spread")


# ---- 1. the loss report is a status: the geometry dies ---------------------
r = spread_of("Small loss on 7335/7350 Bear calls — position closed at loss")
check("D193: the msg-4809 loss report opens nothing (spread discarded)",
      r is None, str(r))
r = spread_of("Booked loss on my 7340/7350 bear calls")
check("D193: 'booked loss on ... bear calls' is a status",
      r is None, str(r))
r = spread_of("closed at a loss on the 7335/7350 calls")
check("D193: 'closed at a loss' is a status", r is None, str(r))

# ---- 2. no over-blocking --------------------------------------------------
r = spread_of("Sell SPX 7335C n Buy 7350C n collect $630 to $640 for today")
check("D193: a real entry still keeps its spread",
      isinstance(r, dict) and r.get("legs"), str(r))

# the 3284 contract: image-less card-only spread with narrative text
r = spread_of("market looks heavy here",
              {"instrument": "SPXW", "direction": "short", "action": "entry",
               "entry": 6.8,
               "spread": {"type": "credit", "legs": [
                   {"action": "sell", "strike": 7640.0, "right": "put"},
                   {"action": "buy", "strike": 7630.0, "right": "put"}],
                   "_unverified": True}})
check("D193: the 3284 contract still survives (narrative + coherent card)",
      isinstance(r, dict) and r.get("legs"), str(r))

# the D134 class at the source: a bare % up mark
r = spread_of("10% up on bull puts")
check("D193: a bare '% up' mark kills the spread at the source",
      r is None, str(r))

# ---- 3. the order door refuses the report even with a text structure -------
PLACED, PUSHES, LEDGER = [], [], []
jp.save_state = lambda st: None
jp.push = lambda t, s: PUSHES.append(t)
jp.ledger_row = lambda r: LEDGER.append(r)
jp._load_book = lambda: jp.Book()
jp._save_book = lambda b: None
jp._under_quote = lambda u: 7242.0 if str(u).upper().startswith("SPX") else 638.0
jp.spread_credit_mid = lambda *a, **k: 8.8
jp._tradier_close_status = lambda oid: ("filled", 8.8)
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

st = {"seen_msg": {}, "open": {}, "closed": {}, "alerts_today": 0, "shadow": {}}
jp.open_multileg_tradier(
    {"instrument": "SPXW", "direction": "short", "entry": 8.8,
     "spread": {"type": "credit", "legs": [
         {"action": "sell", "strike": 7335.0, "right": "call"},
         {"action": "buy", "strike": 7350.0, "right": "call"}]}},
    "Small loss on 7335/7350 Bear calls — position closed at loss", "9930",
    st)
check("D193: the loss report places NO order at the door",
      not PLACED, str((len(PLACED), PUSHES[:1])))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
