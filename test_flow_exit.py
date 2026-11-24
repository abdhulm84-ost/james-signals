"""test_flow_exit.py — D154: the flow-flip exit half + its version control.

The build the user ordered with a safety line ("if things are falling apart
the trades becomes too tight or lose we can manage with version control"):
flow flip exits LOSERS only — a winner with flow against it is held (cutting
winners is the pattern flip the PATTERN guard warns about). The switch
flow_exit_enabled=false stops it instantly; the git tag v1-entry-confidence
is the code rollback.

Run: python test_flow_exit.py   (exit 0 = green)
"""
import json
import pathlib
import subprocess
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import entry_confidence as ec      # noqa: E402
import james_pipe as jp            # noqa: E402

FAILS = []


def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)


# ---- seams ---------------------------------------------------------------
CLOSED, PUSHES, LEDGER = [], [], []
jp.close_trade = lambda t, px, why, st: (CLOSED.append((t["id"], px, why)),
                                         t.update(status="closed"))
jp.push = lambda t, s: PUSHES.append(t)
jp.ledger_row = lambda r: LEDGER.append(r)
jp.market_open_now = lambda: True
jp.spread_mark = lambda t: t["_mark"]
ec._budget_take = lambda: True


def mktr(**kw):
    t = {"id": kw.get("id", "T1"), "instrument": "SPXW",
         "symbol": "SPXW", "status": "open_tradier", "direction": "short",
         "entry": 4.3, "opened": kw.get("opened", "2026-11-23 09:00:00"),
         "opt_underlying": "SPX",
         "legs": [(7060.0, "put", "sell"), (7050.0, "put", "buy")],
         "_mark": kw.get("mark", 5.0)}
    return t


def run(st, side):
    CLOSED.clear(); PUSHES.clear()
    ec.flow_side = lambda under, minutes=10: (side, {"prints": 30}, 20)
    ec.flow_exit_pass(st)


# ---- 1. loser + flow against -> closes ------------------------------------
st = {"open": {"T1": mktr()}}
run(st, "BEARISH")                    # short put spread = BULLISH stance
check("loser + flow against -> flow exit fires",
      CLOSED and CLOSED[0][2].startswith("flow flip"), str(CLOSED))
check("loser exit pushes the FLOWEXIT alert",
      any("FLOW EXIT" in p for p in PUSHES), str(PUSHES[-1:]))
check("loser exit is recorded in the ledger",
      any(r.get("event") == "FLOWEXIT" for r in LEDGER))

# ---- 2. winner + flow against -> held (NEVER cut winners) -----------------
st = {"open": {"T2": mktr(id="T2", mark=3.0)}}     # short: mark 3.0 < entry 4.3 = winner
run(st, "BEARISH")
check("winner + flow against -> HELD (pattern shape protected)",
      not CLOSED and not PUSHES, str((CLOSED, PUSHES)))
check("winner hold is noted on the trade",
      st["open"]["T2"].get("flow_notes"), str(st["open"]["T2"].get("flow_notes")))

# ---- 3. flow agrees -> nothing -------------------------------------------
st = {"open": {"T3": mktr(id="T3", mark=5.0)}}
run(st, "BULLISH")
check("flow agreeing -> nothing happens", not CLOSED, str(CLOSED))

# ---- 4. min-hold + cooldown + switch + market shut -----------------------
st = {"open": {"T4": mktr(id="T4", opened=time.strftime(
    "%Y-%m-%d %H:%M:%S", time.localtime(time.time() - 60)))}}
run(st, "BEARISH")
check("min-hold: young position is never flow-exited", not CLOSED, str(CLOSED))

st = {"open": {"T5": mktr(id="T5", _mark=5.0)}}
st["open"]["T5"]["_flow_next"] = time.time() + 999
run(st, "BEARISH")
check("cooldown respected", not CLOSED, str(CLOSED))

_RU = jp.market_open_now
jp.market_open_now = lambda: False
st = {"open": {"T6": mktr(id="T6")}}
run(st, "BEARISH")
jp.market_open_now = _RU
check("market shut -> no flow exits", not CLOSED, str(CLOSED))

_RI = jp.CFG.get("flow_exit_enabled", True)
jp.CFG["flow_exit_enabled"] = False
st = {"open": {"T7": mktr(id="T7")}}
run(st, "BEARISH")
jp.CFG["flow_exit_enabled"] = _RI
check("flow_exit_enabled=false stops it instantly (rollback switch)",
      not CLOSED, str(CLOSED))

# ---- 5. errors never disturb the manage pass -----------------------------
ec.flow_side = lambda under, minutes=10: 1 / 0
st = {"open": {"T8": mktr(id="T8")}}
try:
    ec.flow_exit_pass(st)
    ok_err = True
except Exception:
    ok_err = False
check("flow errors never raise (manage stays intact)", ok_err)

# ---- 6. version control present ------------------------------------------
r = subprocess.run(["git", "tag", "-l", "v1-entry-confidence"],
                   capture_output=True, text=True,
                   cwd=str(pathlib.Path(__file__).parent))
check("version: rollback tag v1-entry-confidence exists",
      "v1-entry-confidence" in r.stdout, r.stdout)
cfg = json.loads((pathlib.Path(__file__).parent / "config.json")
                 .read_text(encoding="utf-8"))
check("version: flow_exit switches live in config (fast rollback)",
      "flow_exit_enabled" in cfg and "flow_exit_cooldown_s" in cfg)

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
