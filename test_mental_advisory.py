"""test_mental_advisory.py — the MENTAL-MODE advisory lane (2026-11-30).

His playbook's recommendations (book the first dip / pre-position / conviction
claims / pull-back re-entry) recorded as advisory rows and COMPARED WITH EACH
OUTCOME — "then we know where that mental mode stands". READ-ONLY: advisory
only, never orders; the pipe hooks advise()/on_close() in try/except.

Run: python test_mental_advisory.py   (exit 0 = green)
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import mental_advisory as ma        # noqa: E402
import james_pipe as jp             # noqa: E402

FAILS = []


def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)


ma.CSV = pathlib.Path("_t_mental_advisory.csv")
if ma.CSV.exists():
    ma.CSV.unlink()
jp.push = lambda t, s: None
jp.log = lambda m: None

ST = {"seen_msg": {}, "open": {"T1": {"id": "T1", "instrument": "SPXW",
                                      "direction": "short", "entry": 5.85,
                                      "status": "open_tradier",
                                      "_exit_mark": 5.70}},
      "closed": {}, "alerts_today": 0}


def hit(text, norm=None, st=None):
    for det in ma.DETECTORS:
        r = det(text, norm or {}, st or ST)
        if r:
            return r
    return None


# ---- 1. the four playbook moments -----------------------------------------
r = hit("Pl book gains on spx bear calls", {"instrument": "SPXW"})
check("MA: his exit words fire dip-book (the first-dip moment)",
      r and r[0] == "dip-book" and r[2] == 5.70, str(r))

r = hit("buy SPY 726P at 5 for 11/27", {"instrument": "SPY"})
check("MA: his entry words fire pre-position",
      r and r[0] == "pre-position", str(r))

r = hit("80% on all of them", {"instrument": "RUTW"})
check("MA: a bare % claim fires claim (conviction)",
      r and r[0] == "claim" and "+80%" in r[1], str(r))
r = hit("Nice drop on it", {"instrument": "SPXW"})
check("MA: the qualitative claim fires (D211 capture)",
      r and r[0] == "claim" and "qualitative" in r[1], str(r))
r = ma._claim("100% on IWM Puts, Pl book gains", {"instrument": "IWM"}, ST)
check("MA: the mixed claim+command records the claim (D211)",
      r and r[0] == "claim", str(r))
r = hit("$600 with spx bear calls", {"instrument": "SPXW"})
check("MA: a $ claim fires claim", r and r[0] == "claim" and "$600" in r[1],
      str(r))
check("MA: a discount % never fires claim (D189)",
      hit("40% discount, use Promo code NOFEE40", {}) is None)

r = hit("Waiting for a pull back to enter Bear calls again",
        {"instrument": "SPXW"})
check("MA: the pull-back re-entry words fire pullback",
      r and r[0] == "pullback", str(r))
_ma_pp = ma._pre_position("Pl book gains on SPX Bear calls if online so we "
                          "can wait for pull back to enter Shorts again",
                          {"instrument": "SPXW"}, ST)
check("MA: the 'wait for' exclusion blocks pre-position (live 4775 class)",
      _ma_pp is None, str(_ma_pp))

# ---- 2. the write, the dedupe ---------------------------------------------
rows = ma.advise("80% on all of them", {"instrument": "RUTW"}, "9850", ST)
FAM_RUT = str(jp._canon_underlying("RUTW") or "RUTW")
check("MA: advise() writes the scoreable row (score pending)",
      len(rows) == 1 and rows[0]["score"] == "pending"
      and rows[0]["family"] == FAM_RUT, str(rows))
rows2 = ma.advise("80% on all of them", {"instrument": "RUTW"}, "9850", ST)
check("MA: the replays never double (the dedupe)", rows2 == [], str(rows2))

# a real entry resolves the family's pull-back watch
ma.advise("Waiting for a pull back to enter Bear calls again",
          {"instrument": "SPXW"}, "9851", ST)
rows3 = ma.advise("buy SPY 726P at 5 for 11/27", {"instrument": "SPXW"},
                  "9852", ST)
import csv as _csv
_all = list(_csv.DictReader(ma.CSV.open(encoding="utf-8")))
_pback = [r for r in _all if r["kind"] == "pullback"]
check("MA: the re-entry resolves the pull-back watch as right",
      _pback and _pback[0]["score"] == "right"
      and "re-entered" in _pback[0]["outcome"], str(_pback))

# ---- 3. on_close resolves against the OUTCOME ------------------------------
# claim row (family RUTW) + a trade close: green -> right
ma.on_close({"id": "T9", "instrument": "RUTW", "direction": "short",
             "pnl": 120.0, "exit_price": 5.10})
_rut = [r for r in _csv.DictReader(ma.CSV.open(encoding="utf-8"))
        if r["kind"] == "claim" and r["family"] == FAM_RUT]
check("MA: a green close scores the conviction claim right",
      _rut and _rut[0]["score"] == "right" and "closed pnl +120" in _rut[0]["outcome"],
      str(_rut))

# dip-book with a ref: short spread, close WORSE than ref 5.70 -> right
ma.advise("Pl book gains on spx bear calls", {"instrument": "SPXW"}, "9853", ST)
ma.on_close({"id": "T2", "instrument": "SPXW", "direction": "short",
             "pnl": -45.0, "exit_price": 6.20})
_dip = [r for r in _csv.DictReader(ma.CSV.open(encoding="utf-8"))
        if r["kind"] == "dip-book" and r["msg_id"] == "9853"]
check("MA: booking the dip beat holding (close worse than ref) -> right",
      _dip and _dip[0]["score"] == "right" and "vs ref 5.7" in _dip[0]["outcome"],
      str(_dip))

# the mirror: close BETTER than ref -> the advice was wrong (holding won)
ma.advise("Pl book gains on spx bear calls", {"instrument": "SPXW"}, "9854", ST)
ma.on_close({"id": "T3", "instrument": "SPXW", "direction": "short",
             "pnl": 225.0, "exit_price": 5.10})
_dip2 = [r for r in _csv.DictReader(ma.CSV.open(encoding="utf-8"))
         if r["kind"] == "dip-book" and r["msg_id"] == "9854"]
check("MA: holding beat the dip (close better than ref) -> wrong",
      _dip2 and _dip2[0]["score"] == "wrong", str(_dip2))

# ---- 3b. a never-filled cancel: moot, and the pull-back watch stays armed ---
ma.advise("buy QQQ 640C at 2 for 12/5", {"instrument": "QQQ"}, "9855", ST)
ma.advise("Waiting for a pull back to enter again", {"instrument": "QQQ"},
          "9856", ST)
ma.advise("80% on all of them", {"instrument": "QQQ"}, "9857", ST)
ma.on_close({"id": "T4", "instrument": "QQQ", "direction": "short",
             "entry": 2.0, "pnl": 0.0, "exit_price": 0.0,
             "fill_note": "entry CANCELLED unfilled — play closed"})
_qq = {r["kind"]: r for r in _csv.DictReader(ma.CSV.open(encoding="utf-8"))
       if r["msg_id"] in ("9855", "9856", "9857")}
check("MA: a cancelled entry scores the rows moot (never 'wrong')",
      _qq.get("pre-position", {}).get("score") == "moot"
      and _qq.get("claim", {}).get("score") == "moot",
      str(_qq))
check("MA: the pull-back watch survives a cancel (never resolved at close)",
      _qq.get("pullback", {}).get("score") == "pending",
      str(_qq.get("pullback")))

# ---- 4. isolation: a lane crash can never touch the flow -------------------
_orig = ma.advise
ma.advise = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom"))
jp.save_state = lambda st: None
jp.ledger_row = lambda r: None
jp.hermes_parse = lambda t, photo=None: {
    "instrument": "SPX500", "direction": "short", "action": "entry",
    "entry": None, "stop": None, "targets": [], "confidence": 50,
    "horizon": "", "rationale": "x", "trim": None,
    "spread": None, "option": None}
try:
    jp.process_message("book gains now", "9860", 0, None,
                       {"seen_msg": {}, "open": {}, "closed": {},
                        "alerts_today": 0})
    check("MA: a lane crash never touches the flow", True)
except Exception as e:
    check("MA: a lane crash never touches the flow", False, str(e))
ma.advise = _orig

ma.CSV.unlink(missing_ok=True)
print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
