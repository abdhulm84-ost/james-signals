"""test_d160_replica.py — the naked class trades again, BOUNDED (D160).

The luck probe (2026-11-25): TL4612/TL4617 naked QQQ pairs won +$558 because
QQQ fell — the flip was -$3,671 on the same day's own range, with NO stop and
95 naked minutes. User decision: "we can't skip the class forever — build
cheap protection, it is okay to have -150 instead of a huge dent."

D160: one cheap wing per short leg ('Selling QQQ 635C n 636C' -> sell 635C,
sell 636C, buy 638C, buy 639C at W=3). The pair becomes two verticals; the
loss cap is (2*W - net_credit) x 100. The order limit is repriced to the
replica's own chain mid (his collect prices the naked pair, not the winged
one); no chain mid -> the D158 refusal stands. replica_of keeps the D219
re-send/ADD match working across the synthetic legs.

Run: python test_d160_replica.py   (exit 0 = green)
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


# ---- 1. replica_wings unit -------------------------------------------------
rw = jp.replica_wings([
    {"action": "sell", "strike": 637.0, "right": "call"},
    {"action": "sell", "strike": 638.0, "right": "call"}])
check("D160: a call pair gets 4 legs (2 sells + 2 wings at +3)",
      rw and len(rw) == 4
      and sorted(float(l["strike"]) for l in rw) == [637.0, 638.0, 640.0, 641.0]
      and [str(l["action"]) for l in rw].count("buy") == 2, str(rw))

rwp = jp.replica_wings([
    {"action": "sell", "strike": 638.0, "right": "put"},
    {"action": "sell", "strike": 637.0, "right": "put"}])
check("D160: put wings sit BELOW their shorts (cap the drop)",
      rwp and sorted(float(l["strike"]) for l in rwp) == [634.0, 635.0, 637.0, 638.0]
      and all(str(l["action"]) == "buy" for l in rwp[2:]), str(rwp))

rwi = jp.replica_wings([
    {"action": "sell", "strike": 7200.0, "right": "call"},
    {"action": "sell", "strike": 7205.0, "right": "call"}], "SPXW")
check("D160: index-scale pairs use the wider wing (+8), snapped to the grid",
      rwi and sorted(float(l["strike"]) for l in rwi) == [7200.0, 7205.0, 7210.0, 7215.0],
      str([l["strike"] for l in (rwi or [])]))
rwr = jp.replica_wings([
    {"action": "sell", "strike": 2725.0, "right": "call"},
    {"action": "sell", "strike": 2740.0, "right": "call"}], "RUTW")
check("D170: RUTW wings land on the 5-point grid (2735/2750, not 2733/2748)",
      rwr and sorted(float(l["strike"]) for l in rwr) == [2725.0, 2735.0, 2740.0, 2750.0],
      str([l["strike"] for l in (rwr or [])]))

check("D160: 3 sells cannot be capped in 4 legs -> None",
      jp.replica_wings([
          {"action": "sell", "strike": 635.0, "right": "call"},
          {"action": "sell", "strike": 636.0, "right": "call"},
          {"action": "sell", "strike": 637.0, "right": "call"}]) is None)
check("D160: a real vertical (1 sell) is not this class",
      jp.replica_wings([
          {"action": "sell", "strike": 635.0, "right": "call"},
          {"action": "buy", "strike": 636.0, "right": "call"}]) is None)

# ---- 2. the gate: pair -> replica placed ------------------------------------
PLACED, PUSHES, LEDGER = [], [], []
jp.save_state = lambda st: None
jp.push = lambda t, s: PUSHES.append(t)
jp.ledger_row = lambda r: LEDGER.append(r)
jp._load_book = lambda: jp.Book()
jp._save_book = lambda b: None
jp._under_quote = lambda u: 638.0
jp.spread_credit_mid = lambda *a, **k: 4.3
jp._tradier_close_status = lambda oid: ("filled", 4.3)
jp.time.sleep = lambda s: None
try:
    import entry_confidence as _ec
    _ec.advise = lambda *a, **k: {}
except Exception:
    pass


class _FakeTradier:
    venue = "tradier"

    def place(self, rec):
        PLACED.append(rec)
        import james_exec as je
        return je.ExecResult(ok=True, venue="tradier", order_id="T1",
                             reason="stub")


jp._TRADIER = lambda: _FakeTradier()


def _norm(sells):
    return {"instrument": "QQQ", "direction": "short", "entry": 4.32,
            "spread": {"type": "credit", "legs": sells},
            "confidence": 75, "horizon": "intraday", "rationale": "t"}


st = {"seen_msg": {}, "open": {}, "closed": {}, "alerts_today": 0, "shadow": {}}
jp.open_multileg_tradier(
    _norm([{"action": "sell", "strike": 635.0, "right": "call"},
           {"action": "sell", "strike": 636.0, "right": "call"}]),
    "Selling QQQ 635C n 636C and collecting $170 and $110 for today",
    "9801", st)
check("D160: the pair is PLACED again (class not skipped)",
      len(PLACED) == 1, str((len(PLACED), PUSHES[:1])))
_legs = [(l.strike, l.right, l.action) for l in PLACED[0].legs] if PLACED else []
check("D160: the order carries 4 legs incl. 2 wing buys",
      len(_legs) == 4 and sum(1 for l in _legs if l[2] == "buy") == 2
      and sorted(float(l[0]) for l in _legs) == [635.0, 636.0, 638.0, 639.0],
      str(_legs))
check("D160: the limit is the REPLICA chain mid (4.3), not his 4.32/1.70",
      PLACED and abs(float(PLACED[0].credit) - 4.3) < 1e-9, str(PLACED[0].credit if PLACED else None))
check("D160: loud shield push + REPLICA ledger row",
      any("NAKED REPLICA" in p for p in PUSHES)
      and any(r.get("event") == "REPLICA" for r in LEDGER),
      str(PUSHES[:1]))
check("D160: the cap estimate rides the push ($170 = (2*3 - 4.3)*100)",
      any("NAKED REPLICA" in p and "$170" in p for p in PUSHES), str(PUSHES[:1]))
_tid = "TL9801"
check("D160: booked with replica_of (re-send dedupe across synthetic legs)",
      st.get("open", {}).get(_tid, {}).get("replica_of")
      == [(635.0, "call", "sell"), (636.0, "call", "sell")],
      str(st.get("open", {}).get(_tid, {}).get("replica_of")))

# ---- 3. fallbacks: no chain mid / config off / 3 sells ----------------------
PLACED.clear(); PUSHES.clear(); LEDGER.clear()
jp.spread_credit_mid = lambda *a, **k: None
jp.open_multileg_tradier(
    _norm([{"action": "sell", "strike": 635.0, "right": "call"},
           {"action": "sell", "strike": 636.0, "right": "call"}]),
    "Selling QQQ 635C n 636C and collecting $80 and $85 for today",
    "9802", {"seen_msg": {}, "open": {}, "closed": {}, "alerts_today": 0,
             "shadow": {}})
check("D160: no chain mid -> the D158 refusal stands (fail-closed)",
      not PLACED and any("NAKED PACKAGE" in p for p in PUSHES)
      and any(r.get("event") == "PARKED" and "D158" in str(r.get("reason"))
              for r in LEDGER), str((len(PLACED), PUSHES[:1])))

PLACED.clear(); PUSHES.clear(); LEDGER.clear()
jp.spread_credit_mid = lambda *a, **k: 4.3
jp.CFG["naked_replica_enabled"] = False
jp.open_multileg_tradier(
    _norm([{"action": "sell", "strike": 635.0, "right": "call"},
           {"action": "sell", "strike": 636.0, "right": "call"}]),
    "Selling QQQ 635C n 636C and collecting $170 and $110 for today",
    "9803", {"seen_msg": {}, "open": {}, "closed": {}, "alerts_today": 0,
             "shadow": {}})
jp.CFG["naked_replica_enabled"] = True
check("D160: config off -> old refusal behaviour intact",
      not PLACED and any("NAKED PACKAGE" in p for p in PUSHES), str(PUSHES[:1]))

PLACED.clear(); PUSHES.clear(); LEDGER.clear()
jp.open_multileg_tradier(
    _norm([{"action": "sell", "strike": 635.0, "right": "call"},
           {"action": "sell", "strike": 636.0, "right": "call"},
           {"action": "sell", "strike": 637.0, "right": "call"}]),
    "Selling QQQ 635C n 636C n 637C and collecting $500 for today",
    "9804", {"seen_msg": {}, "open": {}, "closed": {}, "alerts_today": 0,
             "shadow": {}})
check("D160: 3 sells (6 legs with wings) still refuse — venue takes 4",
      not PLACED and any("NAKED PACKAGE" in p for p in PUSHES), str(PUSHES[:1]))

# ---- 4. re-send of a booked replica: the D219 ADD, never a twin -------------
PLACED.clear(); PUSHES.clear(); LEDGER.clear()
_exp = str(jp._signal_expiry(None, "for today", asof=None))
st2 = {"seen_msg": {}, "closed": {}, "alerts_today": 0, "shadow": {},
       "open": {"TL9805": {
           "id": "TL9805", "instrument": "QQQ", "status": "open_tradier",
           "entry": 4.3, "expiry": _exp,
           "legs": [(635.0, "call", "sell"), (636.0, "call", "sell"),
                    (638.0, "call", "buy"), (639.0, "call", "buy")],
           "replica_of": [(635.0, "call", "sell"), (636.0, "call", "sell")]}}}
jp.open_multileg_tradier(
    _norm([{"action": "sell", "strike": 635.0, "right": "call"},
           {"action": "sell", "strike": 636.0, "right": "call"}]),
    "Selling QQQ 635C n 636C and collecting $170 and $110 for today",
    "9806", st2)
# D219 (2026-12-03): a fresh re-call of a structure we hold is his scale-in —
# the replica_of signature matches the 2-sell text to the booked pair, the ADD
# merges into TL9805 and no second position ever opens.
check("D160: a re-send matches replica_of and ADDS — no twin opened",
      len(PLACED) == 1 and len(st2["open"]) == 1
      and any("ADD" in str(r.get("reason", "")) for r in LEDGER),
      str((len(PLACED), LEDGER[-2:])))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
