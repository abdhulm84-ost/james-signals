"""test_d172_combine_legs.py — the combine must not flip venue sides (D172).

TL4715 (2026-11-27): the D169 combine stored single-letter leg codes ('b'/'s')
and james_exec compared action == "buy" / == "sell" EXACTLY:
  entry: the buy leg went out sell_to_open -> the book recorded a bounded
         vertical (max -$1,880), the venue held an unbounded naked short
         pair (true worst ≈ -$13,880 at SPX 7400);
  close: 's' != "sell" sent sell_to_close on SHORT legs -> the venue refuses
         ("must be placed as a Buy to Cover") -> the stuck-close loop that
         retried all day (every retry was a wrong-sided close).

Fix: canonical full-word codes at the combine source + first-letter
normalization at the venue boundary that REFUSES anything not clearly
buy/sell + the naked gate re-run on the combined shape (the D158/D160 gate
runs PRE-combine and keys off the TEXT, which never contains a combo).

Run: python test_d172_combine_legs.py   (exit 0 = green)
"""
import datetime
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp          # noqa: E402
# D146: pin the US clock — the fixtures say "for 11/27"; once the real US
# date rolls past 11/27 the expiry gate parks every entry ("already past").
jp.us_today = lambda: datetime.date(2026, 11, 27)
import james_exec as je          # noqa: E402
from james_core import Leg       # noqa: E402

FAILS = []


def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)


def _raises(fn):
    try:
        fn()
        return False
    except Exception:
        return True


# ---- 1. the combine emits CANONICAL codes --------------------------------
st = {"open": {"TL1": {"id": "TL1", "instrument": "SPXW",
                       "status": "pending_entry", "expiry": "2026-11-27",
                       "entry": 8.10,
                       "legs": [[7320.0, "call", "sell"],
                                [7340.0, "call", "buy"]]}},
      "closed": {}}
mine = [{"action": "sell", "strike": 7305.0, "right": "call"},
        {"action": "buy", "strike": 7320.0, "right": "call"}]
combo, ce, victim = jp._combine_pending(mine, "2026-11-27", "SPXW", st,
                                        "TL1", 6.2)
check("D172: the combine fires on the shared opposite 7320",
      combo is not None and victim == "TL1", str((combo, victim)))
check("D172: combo codes are CANONICAL full words (not 'b'/'s')",
      combo and all(l["right"] in ("call", "put")
                    and l["action"] in ("buy", "sell") for l in combo),
      str(combo))
check("D172: combo = the non-shared legs with their own sides (7340 = BUY)",
      combo and sorted((l["strike"], l["action"]) for l in combo)
      == [(7305.0, "sell"), (7340.0, "buy")], str(combo))
check("D172: the credit sums the two entries", abs(ce - 14.30) < 1e-9, str(ce))

# single-letter INPUTS normalize too (any producer may emit 'c'/'b'/'s')
mine2 = [{"action": "s", "strike": 7305.0, "right": "c"},
         {"action": "b", "strike": 7320.0, "right": "c"}]
combo2, _, _ = jp._combine_pending(mine2, "2026-11-27", "SPXW",
                                   {"open": dict(st["open"]), "closed": {}},
                                   "TL1", 6.2)
check("D172: single-letter INPUTS normalize to full words in the combo",
      combo2 and all(l["action"] in ("buy", "sell")
                     and l["right"] in ("call", "put") for l in combo2),
      str(combo2))

# ---- 2. the venue boundary: side mapping --------------------------------
check("D172: _side maps 'b' -> buy_to_open (the TL4715 entry flip)",
      je.TradierExecutor._side(Leg(strike=7340.0, right="call", action="b"))
      == "buy_to_open")
check("D172: _side maps 's' -> sell_to_open",
      je.TradierExecutor._side(Leg(strike=7305.0, right="c", action="s"))
      == "sell_to_open")
check("D172: full words still map (no regression)",
      je.TradierExecutor._side(Leg(strike=1.0, right="call", action="buy"))
      == "buy_to_open"
      and je.TradierExecutor._side(Leg(strike=1.0, right="put", action="sell"))
      == "sell_to_open")
check("D172: an unrecognized OPEN action REFUSES (fail-closed, never guesses)",
      _raises(lambda: je.TradierExecutor._side(
          Leg(strike=1.0, right="call", action="x"))))
check("D172: close sides reverse correctly for 's' (the stuck-loop fix)",
      je._close_side("s") == "buy_to_close"
      and je._close_side("sell") == "buy_to_close"
      and je._close_side("b") == "sell_to_close"
      and je._close_side("buy") == "sell_to_close")
check("D172: an unrecognized CLOSE action REFUSES",
      _raises(lambda: je._close_side("?")))
check("D172: OCC symbol survives single-letter right (first letter)",
      Leg(strike=7340.0, right="c", action="buy", underlying="SPXW",
          expiry="2026-11-27").occ() == "SPXW261127C07340000")

# ---- 3. an all-sells COMBO is capped, never placed raw -------------------
PLACED, PUSHES, LEDGER, CANCELLED = [], [], [], []
jp.save_state = lambda st: None
jp.push = lambda t, s: PUSHES.append(t)
jp.ledger_row = lambda r: LEDGER.append(r)
jp._load_book = lambda: jp.Book()
jp._save_book = lambda b: None
jp._under_quote = lambda u: 7300.0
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
        import james_exec as je2
        return je2.ExecResult(ok=True, venue="tradier", order_id="T1",
                              reason="stub")

    def cancel(self, oid):
        CANCELLED.append(oid)
        return True, ""


jp._TRADIER = lambda: _FakeTradier()
EXP = str(jp._signal_expiry(None, "for 11/27", asof=None))


def _st(rest=None):
    s = {"seen_msg": {}, "closed": {}, "alerts_today": 0, "shadow": {},
         "open": {}}
    if rest:
        s["open"] = rest
    return s


_NORM = {"instrument": "SPXW", "direction": "short", "entry": 6.2,
         "spread": {"type": "credit", "legs": [
             {"action": "sell", "strike": 7305.0, "right": "call"},
             {"action": "buy", "strike": 7320.0, "right": "call"}]}}
_TEXT = "Sell SPX 7305C n Buy 7320C n collect $620 for 11/27"

# the victim is a NAKED pair (all-sells): vertical + naked sharing 7320
# nets to an all-sells combo — the exact TL4715 shape.
def _rest():
    return {"TL2": {"id": "TL2", "instrument": "SPXW",
                    "status": "pending_entry", "expiry": EXP, "entry": 8.10,
                    "order_id": "ORD2",
                    "legs": [[7320.0, "call", "sell"],
                             [7340.0, "call", "sell"]]}}


jp.open_multileg_tradier(dict(_NORM), _TEXT, "9910", _st(_rest()))
check("D172: an all-sells combo is CAPPED with the replica (wings added)",
      len(PLACED) == 1 and len(PLACED[0].legs) == 4
      and sum(1 for l in PLACED[0].legs if str(l.action) == "buy") == 2,
      str([[l.strike, l.action] for l in
           (PLACED[0].legs if PLACED else [])]))
check("D172: the capped combo is priced at the WINGED chain mid (10.0), "
      "not the naked sum",
      PLACED and abs(float(PLACED[0].credit) - 10.0) < 1e-9,
      str(PLACED[0].credit if PLACED else None))
check("D172: the victim's rest is cancelled (the combine still runs)",
      CANCELLED == ["ORD2"], str(CANCELLED))
check("D172: the cap is loud (REPLICA ledger row + push)",
      any(r.get("event") == "REPLICA" for r in LEDGER)
      and any("REPLICA" in p for p in PUSHES),
      str((LEDGER[-1:], PUSHES[:1])))

# (b) no winged mid -> the refusal stands AND the victim's rest survives
PLACED.clear(); PUSHES.clear(); LEDGER.clear(); CANCELLED.clear()
jp.spread_credit_mid = lambda *a, **k: None
jp.open_multileg_tradier(dict(_NORM), _TEXT, "9911", _st(_rest()))
check("D172: no winged mid -> the combined all-sells REFUSES (D158/D172)",
      not PLACED and any("NAKED PACKAGE" in p for p in PUSHES),
      str((len(PLACED), PUSHES[:1])))
check("D172: the refusal leaves the victim's rest UNTOUCHED (not cancelled)",
      CANCELLED == [], str(CANCELLED))
jp.spread_credit_mid = lambda *a, **k: 10.0

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
