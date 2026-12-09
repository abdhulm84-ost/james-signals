"""test_d213_flip_bracket.py — the bracket FLIPS on a stop (D213).

His regime maps are two-sided ("bearish below 27150 / bullish above
27330" — the NDX template, msgs 4471 + 4823). The old one-shot bracket
consumed the plan on the first fire: the 2026-12-01 short stopped at his
bullish line and the recovery long NEVER fired. D213: a fired plan is
dormant while its trade lives; a STOP close flips it (the opposite line
re-arms), a winning close pops it (the plan won).

Run: python test_d213_flip_bracket.py   (exit 0 = green)
"""
import datetime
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


FIRED, LEDGER, PUSHES = [], [], []
jp.save_state = lambda st: None
jp.push = lambda t, s: PUSHES.append(t)
jp.ledger_row = lambda r: LEDGER.append(r)
jp.time.sleep = lambda s: None
jp.us_session_for_today = lambda: datetime.date(2026, 12, 2)
jp.open_hours_between = lambda *a, **k: 1.0


class _BB:
    def resolve_symbol(self, i):
        return i

    def get_quote(self, s):
        return 27146.0


jp.bbc = lambda: _BB()


def fake_open(card, msg_id, st):
    tid = f"B{len(FIRED) + 100}"
    FIRED.append((tid, card["direction"], card["entry"]))
    st.setdefault("open", {})[tid] = {
        "id": tid, "msg_id": msg_id, "instrument": card["instrument"],
        "direction": card["direction"], "entry": card["entry"],
        "stop": card["stop"], "targets": card["targets"], "qty": 0.1,
        "status": "open_bb", "executor": "bb", "pnl": None,
        "rationale": f"armed bracket from msg {msg_id}"}
    return tid


jp.open_trade_bb = fake_open

st = {"armed": {}, "open": {}, "closed": {}, "seen_msg": {},
      "alerts_today": 0}
PLAN = {"id": "AR9", "msg_id": "4823", "instrument": "NDX100",
        "up": 27330.0, "down": 27150.0,
        "sr": {"S1": 27060.0, "S2": 26980.0, "S3": 26900.0,
               "R1": 27400.0, "R2": 27480.0, "R3": 27580.0},
        "session": jp.us_session_for_today().isoformat(),
        "opened": jp.now()}
st["armed"] = {"AR9": dict(PLAN)}

# ---- 1. the short fires (the bearish cross) -------------------------------
jp._under_quote = lambda u: 27146.0
jp.manage_armed(st)
pl = st["armed"].get("AR9") or {}
check("D213: the short fires and the plan SURVIVES for the flip",
      len(FIRED) == 1 and FIRED[0][1] == "short" and pl.get("fired"),
      str((FIRED, pl)))
check("D213: the fired side's line is spent (down cleared, up kept)",
      pl.get("down") is None and pl.get("up") == 27330.0, str(pl))

# ---- 2. dormant while the trade lives (the one-shot protection) ----------
FIRED.clear()
jp._under_quote = lambda u: 27400.0      # the up cross — but the trade lives
jp.manage_armed(st)
check("D213: dormant while the trade is open (no double fire)",
      not FIRED, str(FIRED))

# ---- 3. the STOP close flips the plan -------------------------------------
t = st["open"].pop("B100")
t["status"] = "closed"
t["pnl"] = -26.54
st["closed"]["B100"] = t
jp._under_quote = lambda u: 27300.0
jp.manage_armed(st)
check("D213: the stop close FLIPS (the BRACKET_FLIP row + the plan alive)",
      any(r.get("event") == "BRACKET_FLIP" for r in LEDGER)
      and "AR9" in st["armed"], str([r.get('event') for r in LEDGER]))

# ---- 4. the opposite cross fires the long --------------------------------
FIRED.clear()
jp._under_quote = lambda u: 27345.0
jp.manage_armed(st)
check("D213: the up cross fires the LONG (the flip leg)",
      len(FIRED) == 1 and FIRED[0][1] == "long", str(FIRED))

# ---- 5. a WINNING close pops the plan (the plan won) ---------------------
t2 = st["open"].pop(FIRED[0][0])
t2["status"] = "closed"
t2["pnl"] = 50.0
st["closed"]["B101"] = t2
jp.manage_armed(st)
check("D213: a winning close pops the plan (no third leg)",
      "AR9" not in st["armed"], str(list(st["armed"])))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
