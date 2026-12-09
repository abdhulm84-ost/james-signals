"""test_d164_bb_bracket.py — BlackBull brackets: chase guard, stop buffer, ladder (D164).

The lane went -$129 on three causes: entries chasing 450 pts past the trigger
(B1795442662: 26,803 on a 26,350 line -> -$88), stops sitting exactly ON the
view line (B1795531575 stopped at the 26,150 tick: -$23), and exits at the
nearest target (the +$3 wins). D164: fire only within the chase band past the
trigger; stop = the thesis line buffered beyond the touch; exit = the SECOND
line (the first is profit territory).

Run: python test_d164_bb_bracket.py   (exit 0 = green)
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp
# the D252 weekend guard: the bracket fire tests are in-session
jp.market_open_now = lambda: True          # noqa: E402

FAILS = []


def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)


FIRED = []
jp.save_state = lambda st: None
jp.push = lambda t, s: None
jp.ledger_row = lambda r: None
jp.open_trade_bb = lambda card, msg_id, st: FIRED.append(card)


def run(px, up=25500.0, down=25300.0, sr=None):
    FIRED.clear()
    jp._under_quote = lambda u: px
    plan = {"id": "AR1", "msg_id": "9901", "instrument": "NDX100",
            "up": up, "down": down,
            "sr": sr if sr is not None else {"S1": 25200.0, "S2": 25100.0,
                                             "S3": 25000.0, "R1": 25600.0,
                                             "R2": 25700.0, "R3": 25800.0},
            "session": jp.us_session_for_today().isoformat(),
            "opened": jp.now()}
    st = {"armed": {"AR1": plan}}
    jp.manage_armed(st)
    return FIRED[0] if FIRED else None


# ---- 1. normal fire: buffered stop + ladder target -------------------------
c = run(25510.0)                     # 0.04% past the up trigger
check("D164: fires in the chase band (long above the trigger)",
      c and c["direction"] == "long", str(c))
check("D164: stop buffered BEYOND the down line (not on the tick)",
      c and abs(c["stop"] - 25300.0 * 0.997) < 0.01, str(c and c["stop"]))
check("D164: exit target is the SECOND line (R2 25700, not R1 25600)",
      c and c["targets"] == [25700.0], str(c and c["targets"]))

# ---- 2. chase guard: far past the trigger -> no fire -----------------------
c = run(25800.0)                     # 1.2% past — the -$88 class
check("D164: far past the trigger does not chase (no entry)",
      c is None)

# ---- 3. short side: mirrored stop buffer + ladder -------------------------
c = run(25290.0)                     # 0.04% below the down trigger
check("D164: fires short below the trigger",
      c and c["direction"] == "short", str(c))
check("D164: short stop buffered ABOVE the up line",
      c and abs(c["stop"] - 25500.0 * 1.003) < 0.01, str(c and c["stop"]))
check("D164: short exit target is the second line down (S2 25100)",
      c and c["targets"] == [25100.0], str(c and c["targets"]))

# ---- 4. single-line fallback: nearest line is the target -------------------
c = run(25510.0, sr={"R1": 25600.0})
check("D164: with one line only, that line is the target",
      c and c["targets"] == [25600.0], str(c and c["targets"]))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
