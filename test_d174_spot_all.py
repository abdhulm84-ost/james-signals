"""test_d174_spot_all.py — every short structure needs a plausible spot (D174).

The ITM guard ran only on 2-leg same-right spreads: the D160 replica (4 legs)
entered BLIND (msg 4709 RUTW had no spot at all and no guard ever looked) and
a wrong-market print (the D133 lesson: RUT came back as an SPX level) could
pass the drift check as 'OTM'. Any structure with a short leg now needs a
quotable, band-checked spot — bad_print_spot(): 0.4x-2.5x the short strikes —
or it parks (spot guard unavailable), never sends unchecked.

Run: python test_d174_spot_all.py   (exit 0 = green)
"""
import datetime
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp          # noqa: E402
# D146: pin the US clock — the fixtures say "for 11/27"; once the real US
# date rolls past 11/27 the expiry gate parks every entry ("already past").
jp.us_today = lambda: datetime.date(2026, 11, 27)

FAILS = []


def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)


# ---- 1. the plausibility band --------------------------------------------
check("D174: a same-market spot passes the band",
      jp.bad_print_spot(7242.0, [7225.0, 7260.0]) is True)
check("D174: a cross-market print (SPX level for RUT strikes) fails",
      jp.bad_print_spot(7242.0, [2725.0, 2740.0]) is False)
check("D174: RUT's own print passes its strikes",
      jp.bad_print_spot(2743.0, [2725.0, 2740.0]) is True)
check("D174: zero/None/garbage spot fails",
      not jp.bad_print_spot(None, [100.0])
      and not jp.bad_print_spot(0, [100.0])
      and not jp.bad_print_spot("x", [100.0]))
check("D174: an empty strike list fails (never bless blind)",
      jp.bad_print_spot(100.0, []) is False)

# ---- 2. the gate through the real entry path -----------------------------
PLACED, PUSHES, LEDGER = [], [], []
jp.save_state = lambda st: None
jp.push = lambda t, s: PUSHES.append(t)
jp.ledger_row = lambda r: LEDGER.append(r)
# stub the park (its CSV dedupe swallows re-runs and the live register must
# not collect fixture rows) — record the row ourselves so the assertions hold
jp.park_signal = lambda norm, mid, text, why: LEDGER.append(
    {"event": "PARKED", "msg_id": mid, "reason": why})
jp._load_book = lambda: jp.Book()
jp._save_book = lambda b: None
jp.spread_credit_mid = lambda *a, **k: 10.0
jp._tradier_close_status = lambda oid: ("filled", 10.0)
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

# the D160 replica path: the TEXT drives the legs (msg 4709's class — a
# naked pair), the D158 gate widens it to 4 legs, then the SPOT-ALL guard
# must see a plausible spot for those shorts before anything sends.
_REPLICA = {"instrument": "RUTW", "direction": "short", "entry": 10.0,
            "spread": {"type": "credit", "legs": [
                {"action": "sell", "strike": 2725.0, "right": "call"},
                {"action": "sell", "strike": 2740.0, "right": "call"}]}}
_TEXT = "RUT sell 2725c n 2740c for 11/27"


def _st():
    return {"seen_msg": {}, "open": {}, "closed": {}, "alerts_today": 0,
            "shadow": {}}


# (a) no spot at all -> the 4-leg replica PARKS (the 4709 incident)
jp._under_quote = lambda u: None
jp.open_multileg_tradier(dict(_REPLICA), _TEXT, "9740", _st())
check("D174: a 4-leg short structure with NO spot parks (never blind)",
      not PLACED and any("SPOT GUARD UNAVAILABLE" in p for p in PUSHES)
      and any(r.get("event") == "PARKED" for r in LEDGER),
      str((len(PLACED), PUSHES[:1])))

# (b) a wrong-market print (SPX level for RUT) -> parks (the D133 class)
PLACED.clear(); PUSHES.clear(); LEDGER.clear()
jp._under_quote = lambda u: 7242.0
jp.open_multileg_tradier(dict(_REPLICA), _TEXT, "9741", _st())
check("D174: a cross-market print parks (bad print, D133 class)",
      not PLACED and any("implausible" in p for p in PUSHES),
      str((len(PLACED), PUSHES[:1])))

# (c) the real RUT print -> the replica places (the guard passes)
PLACED.clear(); PUSHES.clear(); LEDGER.clear()
jp._under_quote = lambda u: 2743.0
jp.open_multileg_tradier(dict(_REPLICA), _TEXT, "9742", _st())
check("D174: a plausible spot lets the replica place (4 legs)",
      len(PLACED) == 1 and len(PLACED[0].legs) == 4,
      str((len(PLACED), PUSHES[:1])))

# (d) regression: a 2-leg spread still places with a healthy cushion
PLACED.clear(); PUSHES.clear(); LEDGER.clear()
jp._under_quote = lambda u: 7242.0
jp.open_multileg_tradier(
    {"instrument": "SPXW", "direction": "short", "entry": 8.0,
     "spread": {"type": "credit", "legs": [
         {"action": "sell", "strike": 7260.0, "right": "call"},
         {"action": "buy", "strike": 7275.0, "right": "call"}]}},
    "Sell SPX 7260C n Buy 7275C n collect $800 for 11/27", "9743", _st())
check("D174: a 2-leg spread with a plausible spot still places (no regression)",
      len(PLACED) == 1, str((len(PLACED), PUSHES[:1])))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
