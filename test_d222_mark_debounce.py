"""test_d222_mark_debounce.py — the crossing must PERSIST (D222).

The 2026-12-02 MSFT stop fired on a one-cycle gappy mid (2.32 vs the real
1.69) and kicked us out of a trade that settled a winner for James. The
D216 confirm re-reads the same chain mid seconds later — a gappy mid
survives that. D222: the fire waits for the SECOND consecutive crossed
cycle; a brand-new crossing is noise until it persists. The first cycle
after entry has no previous mark — the confirm alone governs (the MU class).

Run: python test_d222_mark_debounce.py   (exit 0 = green)
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp             # noqa: E402

FAILS = []
def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)

jp.save_state = lambda st: None
jp.push = lambda t, s: None
jp.ledger_row = lambda r: None
jp.time.sleep = lambda s: None

t = {"id": "X1", "instrument": "MSFT", "legs": []}

# the MSFT shape: the prev mark 1.70 (uncrossed), the new mid 2.32 crosses 2.25
t["_prev_mark"] = 1.70
ok, why = jp.mark_fire_ok(t, 2.32, lambda: 2.32, 2.25, "ge")
check("D222: a NEW crossing is held (the one-cycle mid)",
      ok is False and "D222" in why, why)

# the second consecutive crossed cycle: the prev 2.30 also crossed -> fires
t["_prev_mark"] = 2.30
ok, why = jp.mark_fire_ok(t, 2.32, lambda: 2.30, 2.25, "ge")
check("D222: the second crossed cycle fires", ok is True, why)

# the first cycle after entry: no previous mark -> the confirm governs
t2 = {"id": "X2", "instrument": "MU", "legs": []}
ok, why = jp.mark_fire_ok(t2, 27.77, lambda: 27.80, 12.90, "ge")
check("D222: no previous mark -> the confirm alone governs (the MU class)",
      ok is True, why)

# the target side (le): the same persist rule
t3 = {"id": "X3", "instrument": "SPXW", "legs": []}
t3["_prev_mark"] = 5.20
ok, why = jp.mark_fire_ok(t3, 4.80, lambda: 4.81, 4.85, "le")
check("D222: a new DOWN-crossing is held too", ok is False, why)

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
