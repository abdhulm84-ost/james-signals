"""test_d233_target_done.py — the 'target done' status is a claim (D233).

Msg 4903 '1st target done✅' — his level hit. The claim detector missed
the form (no %/money verb). User: 'fix this one'.

Run: python test_d233_target_done.py   (exit 0 = green)
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import intent_layer as il           # noqa: E402

FAILS = []
def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)

check("D233: '1st target done' captures",
      any("target-done" in c for c in il.claims_in("1st target done✅")),
      str(il.claims_in("1st target done✅")))
check("D233: 'T1 done' captures",
      any("target-done" in c for c in il.claims_in("T1 done")))
check("D233: 'tp1 is done' captures",
      any("target-done" in c for c in il.claims_in("tp1 is done")))
check("D233: an entry call is not a claim",
      il.claims_in("Sell SPX 7410C n Buy 7430C n collect $880 to $890") == [])
check("D233: the % claims still capture",
      il.claims_in("Take gains, 35% again") == ["+35%"])

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
