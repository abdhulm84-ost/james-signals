"""test_d243_recap_sweep.py — the after-hours recap exit never sweeps rests.

The 4917 incident (2026-12-04): his 23:39 ET recap batch carried the call
('Sell SPX 7380C n Buy 7390C n collect $440 to $450 for 12/4' — the Friday
re-call) AND 'Take gains on bear calls' with the +$2,250 result card of the
trade he had already closed that day. Our rest queued automatically
('entry queued — market shut') and the recap exit swept it 15 min later
(pre-D237 code — D237 landed 42 min after the sweep). D243 closes the
class: a shut-market exit closes FILLED positions only, never a rest; and
the D198 late-gate is an IN-SESSION gate (the stale close never refuses a
queued rest).

Run: python test_d243_recap_sweep.py   (exit 0 = green)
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

CLOSED, SWEPT = [], []
jp.save_state = lambda st: None
jp.push = lambda t, s: None
jp.ledger_row = lambda r: None
jp.time.sleep = lambda s: None
jp._lc_finish = lambda *a, **k: None
jp._TRADIER = lambda: type("X", (), {"cancel": lambda *a, **k: (True, "ok")})()

def _close(t, price, reason, st):
    CLOSED.append(t["id"])
    st.setdefault("closed", {})[t["id"]] = t
    st.get("open", {}).pop(t["id"], None)

def _sweep(t, why, st):
    SWEPT.append(t["id"])
    st.setdefault("closed", {})[t["id"]] = t
    st.get("open", {}).pop(t["id"], None)

jp.close_trade = _close
jp._cancel_entry = _sweep

LEGS = [[7380.0, "call", "sell"], [7390.0, "call", "buy"]]

def mktrade(tid, status, mark=6.0):
    """mark 6.0 on entry 8.8 = green (the close is cheaper than the credit)."""
    return {"id": tid, "instrument": "SPXW", "symbol": "SPXW",
            "opt_underlying": "SPX", "direction": "short",
            "entry": 8.8, "_exit_mark": mark, "status": status,
            "executor": "tradier", "legs": [list(l) for l in LEGS],
            "expiry": "2026-12-04", "qty": 1}

NORM = {"instrument": "", "msg_id": "4921"}
EXIT = "Take gains on bear calls"

def run(book, shut):
    CLOSED.clear()
    SWEPT.clear()
    st = {"open": dict(book), "closed": {}}
    jp.market_open_now = lambda: not shut
    jp.handle_exit_update("exit", dict(NORM), "4921", st, EXIT)
    return sorted(CLOSED), sorted(SWEPT), sorted(st.get("open", {}))

print("D243 — the shut-market exit closes FILLED positions only")
c, s, o = run({"R": mktrade("R", "pending")}, shut=True)
check("the 4917 shape: the recap exit keeps the queued rest", (c, s, o),
      ([], [], ["R"]))
c, s, o = run({"F": mktrade("F", "open_tradier"),
               "R": mktrade("R", "pending")}, shut=True)
check("recap + our own filled play: the fill closes, the re-call rest stays",
      (c, s, o), (["F"], [], ["R"]))

print("D243 — the in-session mirror carve is unchanged")
c, s, o = run({"F": mktrade("F", "open_tradier"),
               "R": mktrade("R", "pending")}, shut=False)
check("in-session: the same-key mirror still sweeps",
      (c, s, o), (["F"], ["R"], []))
c, s, o = run({"R": mktrade("R", "pending")}, shut=False)
check("in-session D237: no filled play = no mirror to chase",
      (c, s, o), ([], [], ["R"]))

print("D243 — the late-gate is an in-session gate")
LATE = {"reasons": ["late: market 2.85 vs his 4.4 (35% unfavourable)"]}
jp.market_open_now = lambda: True
check("in-session gap still refuses", jp._late_refusal_gate(LATE), True)
jp.market_open_now = lambda: False
check("shut market: the stale close never refuses the queued rest",
      jp._late_refusal_gate(LATE), False)
jp.market_open_now = lambda: True
check("no gap: no refusal", jp._late_refusal_gate({"reasons": []}), False)

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
