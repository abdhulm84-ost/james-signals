"""test_d281_thesis_link.py — the thesis chains to the open position
(2026-12-10, the user: "prediction related to earlier post : Sell SPX
7220P n Buy 7210P... ?").

D281: entry messages leave no LC- thread (the D119 threads only the
narrative classes), so a prediction explaining a live trade never linked
to it. The fallback matches the OPEN POSITION by instrument and chains
the thesis: the LINK row + the position keeps the thesis (the T-x verify
reads it as the hold evidence).

Run: python test_d281_thesis_link.py   (exit 0 = green)
"""
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp                     # noqa: E402
import trade_lifecycle as tlc               # noqa: E402

# isolate the fallback: no lifecycle thread exists for the entry class (the
# D119 gap) — the real store's old SPX threads must not steal the match
tlc.comment_lifecycle = lambda *a, **k: "LC-test"
tlc.related_and_link = lambda *a, **k: None

FAILS = []
ROWS = []


def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)


jp.save_state = lambda s: None
jp.push = lambda t, s: None
jp.ledger_row = lambda r: ROWS.append(r)
jp._under_quote = lambda u: 7220.5
jp.bbc = lambda: type("B", (), {"get_quote": staticmethod(lambda i: 7220.5)})()
jp.spread_credit_mid = lambda u, e, l: None
jp._load_book = lambda: jp.Book()
jp._save_book = lambda b: None
jp.hermes_parse = lambda t, photo=None: {
    "instrument": "SPX", "direction": "long", "action": "none",
    "entry": None, "stop": None, "targets": [], "confidence": 50,
    "horizon": "", "rationale": "", "trim": None, "spread": None,
    "option": None}
jp.market_open_now = lambda: True

st = {"seen_msg": {}, "open": {
    "TL5081": {"id": "TL5081", "instrument": "SPXW", "symbol": "SPXW",
               "opt_underlying": "SPXW", "status": "open_tradier",
               "direction": "short", "entry": 4.75,
               "legs": [[7220.0, "put", "sell"], [7210.0, "put", "buy"]],
               "expiry": "2026-12-10"}},
    "closed": {}, "alerts_today": 0}

ROWS.clear()
jp.process_message("SPX moving up, we should see a nice bounce overnight",
                   "5082", time.time(), None, st)
links = [r for r in ROWS if r.get("event") == "LINK"]
check("the thesis LINKS to the open position",
      any("TL5081" in (r.get("reason") or "") for r in links),
      str([(r.get("event"), r.get("reason")) for r in ROWS]))
check("the position keeps the thesis",
      bool(st["open"]["TL5081"].get("thesis")),
      str(st["open"]["TL5081"].get("thesis")))

# the unmatched instrument stays unlinked (the D128 no-ghost rule)
ROWS.clear()
jp.hermes_parse = lambda t, photo=None: {
    "instrument": "ARM", "direction": "long", "action": "none",
    "entry": None, "stop": None, "targets": [], "confidence": 50,
    "horizon": "", "rationale": "", "trim": None, "spread": None,
    "option": None}
jp.process_message("ARM did a double bottom, we will see 180",
                   "5083", time.time(), None, st)
check("an unmatched instrument creates NO ghost link",
      not [r for r in ROWS if r.get("event") == "LINK"], str(ROWS))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)