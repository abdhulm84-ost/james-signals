"""test_d169_runtime.py — the runtime-robustness bundle (D169, 2026-11-27).

User-approved refinements for live-session robustness:
  (2) place.txt — the manual entry/re-place lane through the pipe's own loop
      (no restarts, no state races mid-session).
  (3) the collision auto-combine — a shared contract between two pending
      rests nets into the venue-legal butterfly (the msg 4696 lesson).
  (4) the queue priority lanes — exits first, entries second, commentary last
      (FIFO inside each lane; still one-at-a-time).
  (5) the open-window cadence — 15s fill rechecks around the open.

Run: python test_d169_runtime.py   (exit 0 = green)
"""
import datetime
import json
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


# ---- (4) the priority lanes ------------------------------------------------
check("D169: exits run first",
      jp._item_prio("Pl book gains") == 0, str(jp._item_prio("Pl book gains")))
check("D169: entries run second",
      jp._item_prio("Sell SPX 7200C n Buy 7215C n collect $850 for 11/27") == 1)
check("D169: commentary runs last",
      jp._item_prio("Nice drop on spx, we can make nice gains") == 2)

# ---- (5) the open-window helper -------------------------------------------
_j = jp._us_session_bounds(datetime.date(2026, 11, 27))
_orig_now = jp.datetime
class _DT(datetime.datetime):
    @classmethod
    def now(cls, tz=None):
        return _j[0] + datetime.timedelta(seconds=120)
jp.datetime = _DT
try:
    check("D169: inside the open window reads fast-cadence",
          jp._fast_open_window() is True)
finally:
    jp.datetime = _orig_now

# ---- (2) place.txt + (3) auto-combine through the order door ---------------
PLACED, PUSHES, LEDGER, CANCELLED = [], [], [], []
jp.save_state = lambda st: None
jp.push = lambda t, s: PUSHES.append(t)
jp.ledger_row = lambda r: LEDGER.append(r)
jp._load_book = lambda: jp.Book()
jp._save_book = lambda b: None
jp._under_quote = lambda u: 7225.0


def _mid(under, expiry, legs):
    ks = sorted(float(l.get("strike")) for l in legs)
    return 17.9 if ks == [7225.0, 7260.0] else 9.5


jp.spread_credit_mid = _mid
jp._tradier_close_status = lambda oid: ("filled", 17.9)
jp.time.sleep = lambda s: None
jp.park_signal = lambda c, m, t, w: None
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


# (2) place.txt: a JSON line is consumed through the pipe's own path
jp.PLACE = pathlib.Path("_t_place.txt")
jp.PLACE.write_text(json.dumps({
    "norm": {"instrument": "SPXW", "direction": "short", "entry": 9.15,
             "spread": {"type": "credit", "legs": [
                 {"action": "sell", "strike": 7240.0, "right": "call"},
                 {"action": "buy", "strike": 7260.0, "right": "call"}]}},
    "text": "Sell SPX 7240C n Buy 7260C n collect $915 for 11/27",
    "msg_id": "CMD1"}) + "\n", encoding="utf-8")
_st1 = _st()
jp.consume_place(_st1)
check("D169: place.txt jobs execute through the pipe loop",
      len(PLACED) == 1, str([p.credit for p in PLACED]))
jp.PLACE.unlink()

# (3) auto-combine: a shared contract with a PENDING rest -> the butterfly
PLACED.clear(); PUSHES.clear(); LEDGER.clear(); CANCELLED.clear()
rest = {"TL1": {"id": "TL1", "instrument": "SPXW", "status": "pending_entry",
                "expiry": EXP, "entry": 8.40, "order_id": "ORD1",
                "legs": [[7225.0, "call", "sell"], [7240.0, "call", "buy"]]}}
jp.open_multileg_tradier(
    {"instrument": "SPXW", "direction": "short", "entry": 9.50,
     "spread": {"type": "credit", "legs": [
         {"action": "sell", "strike": 7240.0, "right": "call"},
         {"action": "buy", "strike": 7260.0, "right": "call"}]}},
    "Sell SPX 7240C n Buy 7260C n collect $950 for 11/27", "9901", _st(rest))
check("D169: the shared 7240 cancels — ONE combined order places",
      len(PLACED) == 1
      and sorted(float(l.strike) for l in PLACED[0].legs) == [7225.0, 7260.0],
      str([[l.strike, l.action] for l in (PLACED[0].legs if PLACED else [])]))
check("D169: the combined credit is the sum of the two entries",
      PLACED and abs(float(PLACED[0].credit) - 17.9) < 0.05,
      str([p.credit for p in PLACED]))
check("D169: the victim's resting order is cancelled",
      CANCELLED == ["ORD1"], str(CANCELLED))
check("D169: the combine is loud (COMBINED row + butterfly push)",
      any(r.get("event") == "COMBINED" for r in LEDGER)
      and any("COMBINED" in p for p in PUSHES), str((LEDGER[-1:], PUSHES[:1])))

# (3b) a non-combinable collision (3 legs) keeps the skip
PLACED.clear(); PUSHES.clear(); CANCELLED.clear()
rest2 = {"TL2": {"id": "TL2", "instrument": "SPXW", "status": "pending_entry",
                 "expiry": EXP, "entry": 5.0,
                 "legs": [[7200.0, "call", "sell"], [7215.0, "call", "buy"]]}}
jp.open_multileg_tradier(
    {"instrument": "SPXW", "direction": "short", "entry": 2.0,
     "spread": {"type": "credit", "legs": [
         {"action": "buy", "strike": 7200.0, "right": "call"},
         {"action": "sell", "strike": 7215.0, "right": "call"},
         {"action": "sell", "strike": 7230.0, "right": "call"}]}},
    "Buy 7200C n Sell 7215C n Sell 7230C for 11/27", "9902", _st(rest2))
check("D169: an unclean collision still skips (the D163 path)",
      not PLACED and any("LEG COLLISION" in p for p in PUSHES),
      str((len(PLACED), PUSHES[:1])))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
