"""test_d273_targets_levels.py — the targets LADDER lands as levels
(2026-12-10, msg 5040 "A+ Long with SPX, 7290 and 7300 targets").

The level extractor's role words were SINGULAR ('target') so the plural
"7300 targets" matched nothing — his ladder vanished (the narrative row
was all that remained) while the chart's own card ("SL 7255.3 TP 7291.6")
showed a full bracket. The premium ladders ('Targets $4/5/6.6') must stay
OUT — their numbers are 1-3 digits, below the 4-5 digit level gate.

Run: python test_d273_targets_levels.py   (exit 0 = green)
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp                     # noqa: E402

FAILS = []


def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)


lv = jp.text_levels("A+ Long with SPX, 7290 and 7300 targets")
check("the 5040 ladder captures BOTH levels",
      (7290.0, "target") in lv and (7300.0, "target") in lv, str(lv))
check("the ladder rows are de-duplicated", len(lv) == 2, str(lv))

lv2 = jp.text_levels("targets: 7290/7300")
check("the leading 'targets:' ladder form works",
      (7290.0, "target") in lv2 and (7300.0, "target") in lv2, str(lv2))

lv3 = jp.text_levels("7300 targets after the breakout")
check("the plural bare form works", (7300.0, "target") in lv3, str(lv3))

check("the premium ladder stays OUT ('Targets $4/5/6.6')",
      jp.text_levels("buy MSTR 68C at 3.3 for 12/11\nTargets $4/5/6.6\nSL 1.7") == [],
      str(jp.text_levels("Targets $4/5/6.6")))

# the existing shapes unregressed
lv4 = jp.text_levels("7711 is target, if it breaks 7711 much bigger drop; "
                     "SPX bottom is 7695")
check("'is target' still works", (7711.0, "target") in lv4, str(lv4))
check("'breaks' still works", (7711.0, "break_trigger") in lv4, str(lv4))
check("'bottom is' still works", (7695.0, "bottom") in lv4, str(lv4))
lv5 = jp.text_levels("S1: 29780 R1: 30080")
check("the futures ladder still works",
      (29780.0, "S1") in lv5 and (30080.0, "R1") in lv5, str(lv5))

# ---- end-to-end: the LEVELS row is recorded for the plan ------------
jp.save_state = lambda st: None
jp.push = lambda t, s: None
jp._under_quote = lambda u: 7282.0
jp.bbc = lambda: type("B", (), {"get_quote": staticmethod(lambda i: 7282.0)})()
jp.spread_credit_mid = lambda u, e, l: None
jp.hermes_parse = lambda t, photo=None: {
    "instrument": "SPX", "direction": "long", "action": "entry", "entry": None,
    "stop": None, "targets": [], "confidence": 50, "horizon": "",
    "rationale": "", "trim": None, "spread": None, "option": None}
EVENTS = []
jp.ledger_row = lambda r: EVENTS.append((r.get("event"), r.get("reason") or ""))

EVENTS.clear()
st = {"seen_msg": {}, "open": {}, "closed": {}, "alerts_today": 0}
jp.process_message("A+ Long with SPX, 7290 and 7300 targets", "5040", 0, None, st)
evs = [e for e, _r in EVENTS]
check("the plan records a terminal row", bool(evs), str(evs))
check("no ORDER on the verb-less plan", not ({"ORDER", "PENDING"} & set(evs)), str(evs))
check("the LEVELS row lands for the ladder",
      "LEVELS" in evs or any("7290" in r or "7300" in r for _e, r in EVENTS),
      str(EVENTS))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)