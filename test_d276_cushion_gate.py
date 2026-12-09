"""test_d276_cushion_gate.py — the thin-cushion park must be EARNED by the
verification (2026-12-10, the user: "it shud only park if predicts are
going after verifyig with UW or whatevr best possible way to trade — my
rule is not just only to win it shud also take more trade and win more").

D276: the geometry alone no longer parks a bullish vertical — the
verification (the confidence verdict: the UW flow-referee + the TS
context) decides. Verified positive (the ENTER class) -> the 1-lot
carve-out (the D261 sizing, defined stops, score-first). Negative/absent
-> the park (the D261 shelf label). DOWNSIDE (the rule-design norm): the
geometry risk (the 11/30 IWM twin lost) — bounded by the 1 lot + the
stop; the class score tracks the evidence. The 12/09 batch proved the
direction: 4 calls parked with ENTER 75-90 + flow prints at the short
strike (AMD/MRVL/MU/ARM — his tickets filled all four).

D277: the exit-only class (the _synth_position reconstruction) gets its
entry basis TIMED by the UW tape — the printed theo = the best entry.

Run: python test_d276_cushion_gate.py   (exit 0 = green)
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp                     # noqa: E402
import flow_feed as ff                      # noqa: E402
import terrashade_feed as ts                # noqa: E402

FAILS = []
PARKS = []
ROWS = []
PLACED = []


def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)


class _FakeT:
    def place(self, rec):
        PLACED.append(rec)

        class _Ex:
            order_id = "1"
            ok = True
            reason = "q"
        return _Ex()

    def cancel(self, oid):
        return (True, None)


jp.log = lambda m: None
jp.save_state = lambda *a, **k: None
jp.push = lambda *a, **k: None
jp.ledger_row = lambda r: ROWS.append(r)
jp.park_signal = lambda norm, mid, text, reason, **k: PARKS.append(reason)
jp.market_open_now = lambda: False
jp._session_closed_now = lambda: False
jp._TRADIER = lambda: _FakeT()
jp.opt_quote = lambda *a, **k: 4.95
jp._load_book = lambda: jp.Book()
jp._save_book = lambda b: None

ts._CACHE.clear()
ts._get = lambda *a, **k: {"symbol": "RUT", "spot": 2739.45,
                           "put_wall": 2750.0, "king": 2700.0}
jp._under_quote = lambda u, *a, **k: 2739.45

TEXT = "RuT sell 2750p n buy 2740p n collect $620 for today"


def _norm(conf):
    return {"instrument": "RUT", "direction": "long", "confidence": conf,
            "horizon": "intraday", "entry": 6.2, "targets": [], "stop": None,
            "spread": {"legs": [
                {"strike": 2750, "right": "p", "action": "sell", "qty": 3},
                {"strike": 2765, "right": "p", "action": "buy", "qty": 3}]}}


# ---- D276: the VERIFIED class carves out (1 lot, never parked) -----
PARKS.clear()
PLACED.clear()
ROWS.clear()
jp.open_multileg_tradier(dict(_norm(85)), TEXT, "V1", {"open": {}, "closed": {}})
check("the verified thin cushion TRADES (the carve-out)", bool(PLACED),
      f"placed={len(PLACED)} parks={len(PARKS)}")
check("the carve-out is not parked", not PARKS, str(PARKS[:1]))
if PLACED:
    check("the carve-out is capped at 1 lot",
          all(int(getattr(l, "qty", 1) or 1) == 1 for l in (PLACED[0].legs or [])),
          str([(getattr(l, "strike", None), getattr(l, "qty", None))
               for l in (PLACED[0].legs or [])]))
check("the CARVEOUT row is loud",
      any(r.get("event") == "CARVEOUT" for r in ROWS), str([r.get("event") for r in ROWS]))

# ---- D276: the UNVERIFIED class keeps the park ---------------------
PARKS.clear()
PLACED.clear()
ROWS.clear()
jp.open_multileg_tradier(dict(_norm(40)), TEXT, "V2", {"open": {}, "closed": {}})
check("the unverified thin cushion PARKS", len(PARKS) == 1 and not PLACED,
      f"parks={len(PARKS)} placed={len(PLACED)}")

# ---- D277: the exit-only reconstruction times the entry via the UW -
ff.strike_referee = lambda *a, **k: (2.53, 4)
ROWS.clear()
book = jp.Book()
norm = {"instrument": "AMD", "entry": 2.53, "qty": 5, "expiry": "2026-12-18"}
p = jp._synth_position(book, norm, "the remaining 20% of AMD 440/435 Bull Puts",
                       "X1", jp.now())
check("the reconstruction records the UW entry basis",
      p is not None and "entry basis (D277)" in (p.note or "") and "2.53" in (p.note or ""),
      str(getattr(p, "note", None)))
check("the ENTRY_BASIS row lands for the shadow score",
      any(r.get("event") == "ENTRY_BASIS" for r in ROWS),
      str([r.get("event") for r in ROWS]))

ff.strike_referee = lambda *a, **k: None
p2 = jp._synth_position(jp.Book(), dict(norm), "the rest of AMD 440/435 Bull Puts",
                        "X2", jp.now())
check("no prints -> the pending-history note (never assumed)",
      p2 is not None and "history mold pending" in (p2.note or ""),
      str(getattr(p2, "note", None)))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)