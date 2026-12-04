"""test_d247_fill_gate_exit.py — a doomed entry never gets the ride
(2026-12-05, the TL4949 autopsy: "why that was dragged to 10.40 without
exit... that is the real problem").

The fill gate (D104) judges the entry BROKEN (short strike ITM vs the real
spot / the flow spike) and wants to cancel; the cancel races a broker fill
and the old D130 rule kept the position "with stop protecting". TL4949
kept a broken entry at 6.8 and rode the crash to the stop (tape −$360).
D247: the raced fill books the real position and EXITS it immediately.

Run: python test_d247_fill_gate_exit.py   (exit 0 = green)
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp             # noqa: E402

FAILS = []
def check(name, got, want):
    ok = got == want
    print(f"{'PASS' if ok else 'FAIL'}  {name}  = {got!r}"
          + ("" if ok else f"  want {want!r}"))
    if not ok:
        FAILS.append(name)

CLOSED = []
jp.push = lambda t, s: None
jp.ledger_row = lambda r: None
jp.save_state = lambda st: None
jp.log = lambda m: None
jp._lc_finish = lambda *a, **k: None
jp._warn_entry_fill = lambda *a, **k: None
jp.rebase_levels = lambda t, f: None
jp.market_open_now = lambda: True
jp._under_quote = lambda u: 7323.0
jp._TRADIER = lambda: type("X", (), {
    "cancel": lambda *a, **k: (False, "already filled")})()
jp._tradier_close_status = lambda oid: ("filled", 6.8)
jp._fill_regate = lambda t, st: True        # the gate verdict: EXIT

def _close(t, price, reason, st):
    CLOSED.append((t["id"], reason))
jp.close_trade = _close

def mk(tid="TLB"):
    return {"id": tid, "msg_id": "4949", "status": "pending_entry",
            "instrument": "SPXW", "symbol": "SPXW", "direction": "short",
            "executor": "tradier", "opt_id": "SPXW261204P7330000",
            "order_id": "O1", "entry": 6.8, "qty": 1,
            "legs": [[7330.0, "put", "sell"], [7315.0, "put", "buy"]],
            "expiry": "2026-12-04"}

st = {"open": {"TLB": mk()}, "closed": {}}
jp.manage_once(st)
check("the raced broken fill exits immediately",
      [c[0] for c in CLOSED], ["TLB"])
check("the exit reason names D247",
      any("D247" in str(c[1]) for c in CLOSED), True)
check("the booked note names the thesis break",
      "D247" in str((st["open"].get("TLB") or st["closed"].get("TLB") or {})
                    .get("fill_note", "")), True)

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
