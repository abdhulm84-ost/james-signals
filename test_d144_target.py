"""test_d144_target.py — 'Nth target done' is HIS exit word (D144).

msgs 4526/4541/4572 all read "Nth target done" and went NARRATIVE — the exit
never reached an open position. Now the message takes the D138 fast-exit
path with the D148 scope rules: named ticker/family/strikes, else the single
FILLED instrument; 2+ filled or none -> brain/narrative, never guess.
Unfilled entries are not exposure (D67/D148).

Run: python test_d144_target.py   (exit 0 = green)
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp          # noqa: E402

FAILS = []


def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)


def mk(tid, inst, status="open_tradier"):
    return {"id": tid, "instrument": inst, "symbol": inst, "status": status}


# ---- scope resolution ------------------------------------------------------
st1 = {"open": {"A1": mk("A1", "SPXW")}}
check("D144: one filled position -> the exit binds it",
      jp._exit_fast("1st target done", st1) == "SPXW",
      str(jp._exit_fast("1st target done", st1)))

st2 = {"open": {"A2": mk("A2", "SPXW"), "B2": mk("B2", "QQQ")}}
check("D144: 2 filled, unnamed -> refused (never guess)",
      jp._exit_fast("2nd target done", st2) is None)

st3 = {"open": {"A3": mk("A3", "SPXW"), "B3": mk("B3", "QQQ")}}
check("D144: named ticker beats the ambiguity",
      jp._exit_fast("2nd target done on QQQ", st3) == "",
      str(jp._exit_fast("2nd target done on QQQ", st3)))

st4 = {"open": {"A4": mk("A4", "SPXW", "pending_entry")}}
check("D144: unfilled entries are not exposure (D67 rule)",
      jp._exit_fast("1st target done", st4) is None)

st5 = {"open": {}}
check("D144: nothing open -> no-op",
      jp._exit_fast("1st target done", st5) is None)

# plain exits keep working (regression on the D138 gate)
check("D144: 'take gains' behaviour unchanged",
      jp._exit_fast("take gains", st1) == "SPXW",
      str(jp._exit_fast("take gains", st1)))

# ---- the message really closes the position -------------------------------
st6 = {"open": {"A6": mk("A6", "SPXW")}, "closed": {}}
st6["open"]["A6"].update({"entry": 7.4, "qty": 1, "direction": "short",
                          "legs": [(7255.0, "call", "sell"),
                                   (7270.0, "call", "buy")],
                          "expiry": "2026-11-23"})
_got = []
jp.close_trade = lambda t, px, why, s: (_got.append((t["id"], why)),
                                        s["closed"].__setitem__(t["id"], t),
                                        s["open"].pop(t["id"], None),
                                        t.update(status="closed", pnl=0.0))
jp.push = lambda *a, **k: None
jp.ledger_row = lambda *a, **k: None
jp.log = lambda *a, **k: None
jp.save_state = lambda *a, **k: None
jp.handle_exit_update("exit", {"action": "exit", "instrument": "SPXW"},
                      "4572", st6, text="1st target done")
check("D144: the exit path closes the bound position",
      _got and _got[0][0] == "A6", str(_got))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
