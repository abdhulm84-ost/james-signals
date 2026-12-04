"""test_d248_hold_class.py — hold like James: the 0DTE credit class has no
premium stop (2026-12-05, the TL4949 autopsy + the user: "skipping or
cancel is not the solution and real solution capitalising it").

His 'collect $N for today' trades are hold-to-level: the exits are his
words, the named level, the bell — never a synthesized mark-stop. The
class's only stop is the REAL SPOT breaking a short strike and STAYING
(the wick never exits). D197 stood the stop down while OTM but handed the
trade back to the mark-stop on any wick tick — D248 completes it.

Run: python test_d248_hold_class.py   (exit 0 = green)
"""
import pathlib, sys, time
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp             # noqa: E402

FAILS = []
def check(name, got, want):
    ok = got == want
    print(f"{'PASS' if ok else 'FAIL'}  {name}  = {got!r}"
          + ("" if ok else f"  want {want!r}"))
    if not ok:
        FAILS.append(name)

TODAY = jp.us_session_for_today().isoformat()[:10]
LEGS = [(7330.0, "put", "sell"), (7315.0, "put", "buy")]

print("D248 — the class predicate")
check("the 0DTE unstated-stop credit is the class",
      jp._d248_class(TODAY, LEGS), True)
check("his stated stop stays out of the class",
      jp._d248_class(TODAY, LEGS, stated_stop=True), False)
check("the swing expiry is not the class",
      jp._d248_class("2027-01-15", LEGS), False)
check("the debit is not the class",
      jp._d248_class(TODAY, [(7330.0, "put", "buy"), (7315.0, "put", "sell")]),
      False)

# ---- the manage behaviour -------------------------------------------
CLOSED = []
jp.push = lambda t, s: None
jp.ledger_row = lambda r: None
jp.save_state = lambda st: None
jp.log = lambda m: None
jp._lc_finish = lambda *a, **k: None
jp._warn_entry_fill = lambda *a, **k: None
jp.rebase_levels = lambda t, f: None
jp.market_open_now = lambda: True
jp._TRADIER = lambda: type("X", (), {"cancel": lambda *a, **k: (True, "ok")})()
jp._tradier_close_status = lambda oid: ("open", None)
jp.spread_mark = lambda t: 6.0
jp.opt_mark = lambda t: 6.0

def _close(t, price, reason, st):
    CLOSED.append(reason)
jp.close_trade = _close

def mk():
    return {"id": "TLH", "msg_id": "4949", "status": "open_tradier",
            "instrument": "SPXW", "symbol": "SPXW", "opt_underlying": "SPX",
            "direction": "short", "executor": "tradier", "entry": 6.8,
            "qty": 1, "expiry": TODAY, "_d248_hold": True, "stop": None,
            "legs": [list(l) for l in LEGS], "targets": []}

print("D248 — the wick never exits, the persistent break does")
jp._under_quote = lambda u: 7320.0                 # the short 7330P is ITM
t = mk()
st = {"open": {"TLH": t}, "closed": {}}
jp.manage_once(st)
check("the first broken cycle only starts the timer",
      (t.get("_brk_since") is not None, CLOSED), (True, []))
t["_brk_since"] = time.time() - 11 * 60            # broken for 11 minutes
st = {"open": {"TLH": t}, "closed": {}}
jp.manage_once(st)
check("the persistent break exits (D248)",
      any("D248" in str(c) for c in CLOSED), True)

CLOSED.clear()
jp._under_quote = lambda u: 7345.0                 # OTM — the wick recovered
t = mk()
t["_brk_since"] = time.time() - 30
st = {"open": {"TLH": t}, "closed": {}}
jp.manage_once(st)
check("the recovery resets the timer and holds",
      (t.get("_brk_since"), CLOSED), (None, []))

print("D248 — the mark whipsaw cannot stop the class (the TL4949 shape)")
CLOSED.clear()
jp._under_quote = lambda u: 7345.0                 # OTM: the thesis intact
jp.spread_mark = lambda t: 10.40                   # the lying mark spike
t = mk()
st = {"open": {"TLH": t}, "closed": {}}
jp.manage_once(st)
check("the mark 10.40 spike does NOT stop a holder", CLOSED, [])

print("D248 — the non-class keeps its premium stop")
CLOSED.clear()
jp.spread_mark = lambda t: 10.40
jp._under_quote = lambda u: 7310.0      # a spot consistent with the mark
t = mk()
t["_d248_hold"] = None
t["stop"] = 9.52
st = {"open": {"TLH": t}, "closed": {}}
jp.manage_once(st)
check("the synth-stop class (swings/other) still stops",
      any("stop hit" in str(c) for c in CLOSED), True)

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
