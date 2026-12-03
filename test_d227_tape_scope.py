"""test_d227_tape_scope.py — the unnamed exit scopes itself (D227).

User 2026-12-03 ("yep build the scope"): the unnamed 'book gains' closes
the GREEN ones (the tape defines the gains — the lse_exit_study: 19 GREEN
vs 8 red) — one open family is the obvious scope; several get the green-
only scope; nothing green = the refusal. Guard: the TEXT-imperative only —
a claim misread as an exit (msg 4874) must never close.

Run: python test_d227_tape_scope.py   (exit 0 = green)
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp             # noqa: E402

FAILS = []
def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)

CLOSED = []
jp.save_state = lambda st: None
jp.push = lambda t, s: None
jp.ledger_row = lambda r: None
jp.time.sleep = lambda s: None
jp._lc_finish = lambda *a, **k: None
jp._TRADIER = lambda: type("X", (), {"cancel": lambda *a, **k: (True, "ok")})()

def _close(t, price, reason, st):
    CLOSED.append((t["id"], reason))

jp.close_trade = _close

def mktrade(tid, entry, mark, direction="short"):
    return {"id": tid, "instrument": "SPXW", "symbol": "SPXW",
            "opt_underlying": "SPX", "direction": direction,
            "entry": entry, "_exit_mark": mark, "status": "open_tradier",
            "executor": "tradier", "legs": [[7410.0, "call", "sell"],
                                            [7430.0, "call", "buy"]]}
NORM = {"instrument": "", "msg_id": "4871"}  # empty = the unnamed class

# ---- 1. one open family = the obvious scope (even red) -----------------
CLOSED.clear()
st = {"open": {"A": mktrade("A", 8.8, 9.5)}, "closed": {}}
jp.handle_exit_update("exit", dict(NORM), "4871", st, "all can book gains now")
check("D227: one open family closes on the unnamed exit",
      any(c[0] == "A" for c in CLOSED), str(CLOSED))

# ---- 2. several open -> the GREEN ones only ---------------------------
CLOSED.clear()
st = {"open": {"G": mktrade("G", 8.8, 6.0), "R": mktrade("R", 8.8, 9.5),
               "R2": mktrade("R2", 1.6, 2.3)},
      "closed": {}}
jp.handle_exit_update("exit", dict(NORM), "4871", st, "all can book gains now")
check("D227: several open -> only the green closes",
      [c[0] for c in CLOSED] == ["G"], str(CLOSED))

# ---- 3. all red -> the refusal (nothing closes) -----------------------
CLOSED.clear()
st = {"open": {"R": mktrade("R", 8.8, 9.5), "R2": mktrade("R2", 1.6, 2.3)},
      "closed": {}}
jp.handle_exit_update("exit", dict(NORM), "4871", st, "all can book gains now")
check("D227: all red -> nothing closes", not CLOSED, str(CLOSED))

# ---- 4. a claim misread as an exit never closes ----------------------
CLOSED.clear()
st = {"open": {"G": mktrade("G", 8.8, 6.0)}, "closed": {}}
jp.handle_exit_update("exit", dict(NORM), "4874", st,
                      "If any high risk takers held them, 100% on all SPX bear calls which we got today")
check("D227: the claim-recap never closes (the imperative guard)",
      not CLOSED, str(CLOSED))

# ---- 5. nothing open -> no-op ----------------------------------------
CLOSED.clear()
st = {"open": {}, "closed": {}}
jp.handle_exit_update("exit", dict(NORM), "4871", st, "take gains")
check("D227: nothing open is a no-op", not CLOSED, str(CLOSED))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
