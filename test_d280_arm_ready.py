"""test_d280_arm_ready.py — the ARM-READY form arms the level-close
(2026-12-10, msgs 5058 'SPX above 7335, pl be ready to book gains on 40/50
Bull Puts' + 5065 'SPX over 7260+, Pl book gains on other Bull Puts' — the
user: "what is the gap here").

D280: the level marker (above/over N) beside the book-gains/close command
is the ARM form — the level-triggered close prepares at his level. The
two explicit ladder shapes never matched it. The scope's class-number
('40/50 Bull Puts') is stripped (it is never strike pairs), the marker
word is the SIDE (the DRAM long calls gain ABOVE 42 — the family rule
would say below), and a named instrument never arms another ticker (the
D67 guard).

Run: python test_d280_arm_ready.py   (exit 0 = green)
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp                     # noqa: E402

FAILS = []
ROWS = []


def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)


jp.save_state = lambda s: None
jp.push = lambda t, s: None
jp.ledger_row = lambda r: ROWS.append(r)

# ---- the parser ----------------------------------------------------
pc = jp.parse_target_close(
    "SPX above 7335, pl be ready to book gains on 40/50 Bull Puts")
check("the 5058 arm-ready form parses",
      pc == (7335.0, "Bull Puts"), str(pc))
pc = jp.parse_target_close(
    "SPX over 7260+, Pl book gains on other Bull Puts")
check("the 5065 form parses", pc == (7260.0, "other Bull Puts"), str(pc))
pc = jp.parse_target_close(
    "Let 7240/7250 expire for 100% gains and DRAM over 42+, "
    "Pl book gains on DRAM on remaining")
check("the 5064 DRAM form parses (the instrument named)",
      pc == (42.0, "DRAM on remaining"), str(pc))
check("the legacy ladder form is unregressed",
      jp.parse_target_close("close all QQQ puts at 3.2") == (3.2, "QQQ puts"))
check("a level-less 'book gains' is NOT an arm (the immediate exit)",
      jp.parse_target_close("Pl book gains on the rest") is None)

# ---- the arming ----------------------------------------------------
def _t(tid, under, fam_legs, status="open_tradier"):
    return {"id": tid, "instrument": under, "opt_underlying": under,
            "status": status, "direction": "short", "entry": 2.5,
            "legs": fam_legs, "expiry": "2026-12-18"}


BULL_PUTS = [[440.0, "put", "sell"], [435.0, "put", "buy"]]
LONG_CALLS = [[41.5, "call", "buy"]]

st = {"open": {"T1": _t("T1", "SPX", BULL_PUTS),
               "T2": _t("T2", "DRAM", LONG_CALLS)}}
ROWS.clear()
jp.arm_exit_targets({"instrument": "SPX"},
                    "SPX above 7335, pl be ready to book gains on 40/50 "
                    "Bull Puts", "M1", st)
armed = [t["id"] for t in st["open"].values() if t.get("exit_target")]
check("the arm-ready form arms the bull puts",
      armed == ["T1"], str(armed))
if st["open"]["T1"].get("exit_target"):
    check("the arm's level is his level",
          st["open"]["T1"]["exit_target"]["level"] == 7335.0,
          str(st["open"]["T1"]["exit_target"]))
    check("the side comes from the marker (above)",
          st["open"]["T1"]["exit_target"]["side"] == "above",
          str(st["open"]["T1"]["exit_target"]))

for t in st["open"].values():
    t.pop("exit_target", None)
ROWS.clear()
jp.arm_exit_targets({"instrument": "DRAM"},
                    "Let 7240/7250 expire for 100% gains and DRAM over 42+, "
                    "Pl book gains on DRAM on remaining", "M2", st)
armed = [t["id"] for t in st["open"].values() if t.get("exit_target")]
check("the named instrument arms ONLY its own position (the D67 guard)",
      armed == ["T2"], str(armed))
if st["open"]["T2"].get("exit_target"):
    check("the DRAM long calls arm ABOVE (the marker word, not the family)",
          st["open"]["T2"]["exit_target"]["side"] == "above",
          str(st["open"]["T2"]["exit_target"]))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)