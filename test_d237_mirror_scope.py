"""test_d237_mirror_scope.py — the mirror-cancel scopes to the play (D237).

The Friday rests TL4877/TL4917 were swept by the today-exits as 'stale
mirrors' — a rest with different strikes/later expiry is a SEPARATE play.
And with no filled play among the hits there is no mirror to chase.

Run: python test_d237_mirror_scope.py   (exit 0 = green)
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp             # noqa: E402

FAILS = []
def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)

CANCELLED = []
jp.save_state = lambda st: None
jp.push = lambda t, s: None
jp.ledger_row = lambda r: None
jp.time.sleep = lambda s: None
jp._lc_finish = lambda *a, **k: None
jp._TRADIER = lambda: type("X", (), {"cancel": lambda *a, **k: (True, "ok")})()
jp.market_open_now = lambda: True   # D243: the sweep is in-session-only
_orig_cancel = jp._cancel_entry
jp._cancel_entry = lambda t, why, st: CANCELLED.append(t.get("id"))
jp.close_trade = lambda *a, **k: None

def legs(a, b):
    return [[float(a), "call", "sell"], [float(b), "call", "buy"]]

def mk(tid, st_legs, expiry, status):
    return {"id": tid, "instrument": "SPXW", "symbol": "SPXW",
            "opt_underlying": "SPX", "direction": "short",
            "entry": 5.0, "status": status, "executor": "tradier",
            "legs": st_legs, "expiry": expiry, "qty": 1}

NORM = {"instrument": "", "msg_id": "4921"}

# ---- 1. the same structure + expiry rest IS the mirror (the D209 kept) --
CANCELLED.clear()
st = {"open": {"PLAY": mk("PLAY", legs(7400, 7415), "2026-12-03", "open_tradier"),
               "MIR":  mk("MIR",  legs(7400, 7415), "2026-12-03", "pending_entry")},
      "closed": {}}
jp.handle_exit_update("exit", dict(NORM), "4921", st, "Take gains on bear calls")
check("D237: the same-structure mirror still cancels",
      "MIR" in CANCELLED, str(CANCELLED))

# ---- 2. the different-structure Friday rest STAYS --------------------
CANCELLED.clear()
st = {"open": {"PLAY": mk("PLAY", legs(7400, 7415), "2026-12-03", "open_tradier"),
               "FRI":  mk("FRI",  legs(7380, 7390), "2026-12-04", "pending_entry")},
      "closed": {}}
jp.handle_exit_update("exit", dict(NORM), "4921", st, "Take gains on bear calls")
check("D237: the Friday rest (the different structure/expiry) STAYS",
      "FRI" not in CANCELLED, str(CANCELLED))

# ---- 3. no filled play = no mirror to chase ---------------------------
CANCELLED.clear()
st = {"open": {"FRI": mk("FRI", legs(7380, 7390), "2026-12-04", "pending_entry")},
      "closed": {}}
jp.handle_exit_update("exit", dict(NORM), "4921", st, "Take gains on bear calls")
check("D237: with no filled play the rest stays",
      "FRI" not in CANCELLED, str(CANCELLED))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
