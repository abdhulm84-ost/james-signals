"""test_d162_exit_scope.py — the TEXT's strikes are the exit instruction (D162).

Incident (2026-11-26, msg 4666): "40% take gains on 75/90 bull puts" named his
7075/7090 — but the attached position shot showed the 7085/7070, and the exit
scope UNIONED the image's strikes into the named set. The union satisfied the
"all strikes named" check on OUR 7085/7070 (TL4664) and closed it at the local
worst: -$90 vs his +$1,440 held. Rule: image strikes name the object ONLY when
the text names no strikes (a bare 'Pl book gains' beside a position shot IS
that shot).

Run: python test_d162_exit_scope.py   (exit 0 = green)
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


CLOSED = []
jp.save_state = lambda st: None
jp.push = lambda t, s: None
jp.ledger_row = lambda r: None
jp.quote_for = lambda t: 4.5
jp.spread_mark = lambda t: 4.5
jp.close_trade = lambda t, px, why, st: CLOSED.append((t["id"], px, why))


def _pos(tid, ks):
    return {"id": tid, "instrument": "SPXW", "symbol": "SPXW",
            "status": "open_tradier", "direction": "short", "entry": 5.7,
            "qty": 1, "legs": [[ks[0], "put", "sell"], [ks[1], "put", "buy"]]}


def run(text, img_strikes, positions):
    CLOSED.clear()
    norm = {"instrument": None, "action": "exit", "img_strikes": img_strikes,
            "targets": [], "spread": None}
    jp.handle_exit_update("exit", norm, "9801", {"open": positions},
                          text=text)
    return [c[0] for c in CLOSED]


# ---- 1. the incident: text names 75/90, shot shows 7085/7070 --------------
got = run("40% take gains on 75/90 bull puts", [7085.0, 7070.0],
          {"TL1": _pos("TL1", (7070.0, 7085.0))})
check("D162: text strikes govern — the shot cannot bind the wrong position",
      not got, str(got))

# ---- 2. shorthand that DOES match (last-two-digits) still binds -----------
got = run("40% take gains on 85/70 bull puts", None,
          {"TL1": _pos("TL1", (7070.0, 7085.0))})
check("D162: matching shorthand ('85/70') still closes its own position",
      got == ["TL1"], str(got))

# ---- 3. image binds when the text names no strikes (unchanged) ------------
got = run("Pl book gains", [7070.0, 7085.0],
          {"TL1": _pos("TL1", (7070.0, 7085.0))})
check("D162: bare exit + position shot still closes the shot's position",
      got == ["TL1"], str(got))

# ---- 4. full named strikes, order-insensitive (unchanged) -----------------
got = run("80% on 7025/7040 Bull Puts, Pl book gains", None,
          {"TL1": _pos("TL1", (7040.0, 7025.0))})
check("D162: full named strikes match order-insensitively",
      got == ["TL1"], str(got))

# ---- 5. named strikes matching nothing = no-op ----------------------------
got = run("take gains on 7075/7090 bull puts", None,
          {"TL1": _pos("TL1", (7070.0, 7085.0))})
check("D162: named strikes that match no position never bind one",
      not got, str(got))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
