"""test_d232_his_levels.py — HIS stated levels are the law (D232).

The IBIT call: 'buy IBIT 30C at 0.6, Targets $0.75/0.95/1.3, SL 0.3' — the
rebase scaled the ABSOLUTE price targets with the entry gap (0.75 -> 0.86);
his 0.75 target filled ('1st target done') while ours never armed and we
rode to the stop (-$55). The way he does, we do: his numbers stay. Only
the SYNTHESIZED house levels track the entry gap.

Run: python test_d232_his_levels.py   (exit 0 = green)
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp             # noqa: E402

FAILS = []
def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)

t = {"id": "T", "entry": 0.6, "stop": 0.3,
     "targets": [0.75, 0.95, 1.3], "_levels_stated": True}
jp.rebase_levels(t, 0.69)
check("D232: HIS stated targets stay 0.75/0.95/1.3",
      t["targets"] == [0.75, 0.95, 1.3], str(t["targets"]))
check("D232: HIS stated SL stays 0.3",
      t["stop"] == 0.3, str(t["stop"]))
check("D232: the entry still tracks the fill",
      t["entry"] == 0.69, str(t["entry"]))

t2 = {"id": "T", "entry": 3.8, "stop": 5.32, "targets": [2.0]}
jp.rebase_levels(t2, 4.0)
check("D232: the synthesized levels still scale with the gap",
      t2["stop"] == 5.6 and abs(t2["targets"][0] - 2.1053) < 0.001,
      str((t2["stop"], t2["targets"])))

import inspect
src = inspect.getsource(jp.open_option_trade)
check("D232: the stated flag is set and carried in the option path",
      "_stated = bool" in src and "_levels_stated" in src)

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
