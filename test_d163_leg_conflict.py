"""test_d163_leg_conflict.py — same-strike leg collisions skip before the venue (D163).

Incident (2026-11-26, msg 4671): "Sold 7200C n Bought 7210C for today" died at
Tradier — "Sell short order cannot be placed while you have a current long
position" — because our open TL4670 (7185C/7200C bear call) held the LONG
7200C wing. The venue rejects the whole package; we should know first and
skip with a note (a recorded skip beats a discovered rejection).

Run: python test_d163_leg_conflict.py   (exit 0 = green)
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


EXP = str(jp._signal_expiry(None, "for today", asof=None))


def _st_with(legs, expiry=EXP, tid="TL4670"):
    return {"open": {tid: {"id": tid, "instrument": "SPXW", "symbol": "SPXW",
                           "status": "open_tradier", "expiry": expiry,
                           "legs": legs}}}


# ---- 1. the unit rule ------------------------------------------------------
NEW_7200_7210 = [{"action": "sell", "strike": 7200.0, "right": "call"},
                 {"action": "buy", "strike": 7210.0, "right": "call"}]
HELD_LONG_WING = [(7185.0, "call", "sell"), (7200.0, "call", "buy")]

check("D163: sell vs our long same contract -> collision",
      jp.leg_position_conflict(NEW_7200_7210, EXP, "SPXW",
                               _st_with(HELD_LONG_WING)) == ("TL4670", 7200.0, "c", "s"),
      str(jp.leg_position_conflict(NEW_7200_7210, EXP, "SPXW",
                                   _st_with(HELD_LONG_WING))))
check("D163: buy vs our short same contract -> collision (mirror)",
      jp.leg_position_conflict([{"action": "buy", "strike": 7185.0,
                                 "right": "call"}], EXP, "SPXW",
                               _st_with(HELD_LONG_WING)) == ("TL4670", 7185.0, "c", "b"))
check("D163: same side (sell while short) -> no collision",
      jp.leg_position_conflict([{"action": "sell", "strike": 7185.0,
                                 "right": "call"}], EXP, "SPXW",
                               _st_with(HELD_LONG_WING)) is None)
check("D163: same strike different expiry -> different contract, no collision",
      jp.leg_position_conflict(NEW_7200_7210, "2099-01-01", "SPXW",
                               _st_with(HELD_LONG_WING)) is None)
check("D163: different strikes -> no collision",
      jp.leg_position_conflict([{"action": "sell", "strike": 7230.0,
                                 "right": "call"}], EXP, "SPXW",
                               _st_with(HELD_LONG_WING)) is None)
check("D163: an OPEN ORDER's legs count (the venue's rule — 4696's rejection)",
      jp.leg_position_conflict(NEW_7200_7210, EXP, "SPXW",
                               {"open": {"T1": {"id": "T1",
                                                "instrument": "SPXW",
                                                "status": "pending_entry",
                                                "expiry": EXP,
                                                "legs": list(HELD_LONG_WING)}}})
      is not None)

# ---- 2. the order door: the incident skips with a note ---------------------
PLACED, PUSHES, LEDGER = [], [], []
jp.save_state = lambda st: None
jp.push = lambda t, s: PUSHES.append(t)
jp.ledger_row = lambda r: LEDGER.append(r)
jp._load_book = lambda: jp.Book()
jp._save_book = lambda b: None
jp._under_quote = lambda u: 7205.0
jp.spread_credit_mid = lambda *a, **k: 4.3
jp._tradier_close_status = lambda oid: ("filled", 4.3)
jp.time.sleep = lambda s: None
jp.park_signal = lambda c, m, t, w: LEDGER.append({"event": "PARK_WHY",
                                                   "reason": w})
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

st = {"seen_msg": {}, "closed": {}, "alerts_today": 0, "shadow": {},
      "open": {"TL4670": {"id": "TL4670", "instrument": "SPXW",
                          "symbol": "SPXW", "status": "open_tradier",
                          "expiry": EXP, "entry": 6.2,
                          "legs": [[7185.0, "call", "sell"],
                                   [7200.0, "call", "buy"]]}}}
jp.open_multileg_tradier(
    {"instrument": "SPXW", "direction": "short", "entry": 4.2,
     "spread": {"type": "credit", "legs": [
         {"action": "sell", "strike": 7200.0, "right": "call"},
         {"action": "buy", "strike": 7210.0, "right": "call"}]}},
    "Sold 7200C n Bought 7210C for today n collecting $420 for today",
    "9901", st)
check("D163: the 4671 incident skips — no order reaches the venue",
      not PLACED, str((len(PLACED), PUSHES[:1])))
check("D163: the skip names the colliding position",
      any("LEG COLLISION" in p and "TL4670" in p for p in PUSHES),
      str(PUSHES[:1]))
check("D163: it parks with the D163 reason (counterfactual recorded)",
      any(r.get("event") == "PARKED" and "D163" in str(r.get("reason"))
          for r in LEDGER), str(LEDGER[-2:]))

# ---- 3. no collision -> still places (regression) --------------------------
PLACED.clear(); PUSHES.clear(); LEDGER.clear()
jp.open_multileg_tradier(
    {"instrument": "SPXW", "direction": "short", "entry": 2.0,
     "spread": {"type": "credit", "legs": [
         {"action": "sell", "strike": 7230.0, "right": "call"},
         {"action": "buy", "strike": 7245.0, "right": "call"}]}},
    "Sell SPX 7230C n Buy 7245C n collect $200 for today", "9902",
    {"seen_msg": {}, "closed": {}, "alerts_today": 0, "shadow": {},
     "open": {"TL4670": st["open"]["TL4670"]}})
check("D163: clean package still places (no over-blocking)",
      len(PLACED) == 1, str((len(PLACED), PUSHES[:1])))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
