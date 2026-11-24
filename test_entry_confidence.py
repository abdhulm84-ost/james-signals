"""test_entry_confidence.py — the entry-confidence advisory (D153).

The gauge for "his price is gone — what is a good entry now": score the
trade at the price WE can get (slippage vs his number, quality at market,
LSE flow vs our stance) and warn. v1 is ADVISORY: it must never block,
never raise, and never disturb the entry path.

Run: python test_entry_confidence.py   (exit 0 = green)
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import entry_confidence as ec      # noqa: E402

FAILS = []


def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)


LEGS_P = [{"action": "sell", "strike": 7060.0, "right": "put"},
          {"action": "buy", "strike": 7050.0, "right": "put"}]
NORM = {"instrument": "SPX", "direction": "short", "entry": 4.3}

# ---- scoring ---------------------------------------------------------------
# stub the quote + flow seams (offline)
import james_pipe as jp
_RCM = jp.spread_credit_mid
_REAL_TAKE = ec._budget_take
jp.spread_credit_mid = lambda *a, **k: 2.75          # the 4551 incident price
ec._budget_take = lambda: True
ec.flow_side = lambda under, minutes=10: ("BULLISH", {"prints": 40}, 30)

out = ec.check_entry(dict(NORM), "Sell SPX 7060P n Buy 7050P n collect $430",
                     under="SPX", legs=LEGS_P, tcredit=4.3, expiry="2026-11-23")
check("4551 shape: market 2.75 vs his 4.30 scores CAUTION-or-worse",
      out["verdict"] in ("CAUTION", "SKIP"), str(out))
check("4551 shape: the late/slippage reason is present",
      any("late" in r or "drift" in r for r in out["reasons"]), str(out["reasons"]))
check("4551 shape: thin-at-market quality is flagged",
      any("thin" in r for r in out["reasons"]), str(out["reasons"]))

# his-number market: mid == stated -> strong score, flow agrees (bullish)
jp.spread_credit_mid = lambda *a, **k: 4.25
out2 = ec.check_entry(dict(NORM), "t", under="SPX", legs=LEGS_P,
                      tcredit=4.3, expiry="2026-11-23")
check("fresh entry at his number + agreeing flow -> ENTER",
      out2["verdict"] == "ENTER", str(out2))

# flow disagreement costs
ec.flow_side = lambda under, minutes=10: ("BEARISH", {"prints": 40}, 30)
out3 = ec.check_entry(dict(NORM), "t", under="SPX", legs=LEGS_P,
                      tcredit=4.3, expiry="2026-11-23")
check("flow against our stance drops the verdict",
      out3["score"] < out2["score"]
      and any("flow BEARISH" in r for r in out3["reasons"]), str(out3))
ec.flow_side = lambda under, minutes=10: ("BULLISH", {"prints": 40}, 30)

# ---- advisor is safe -------------------------------------------------------
import james_pipe as jp2
LEDGER, PUSHES = [], []
jp2.ledger_row = lambda r: LEDGER.append(r)
jp2.push = lambda t, s: PUSHES.append(t)
st = {"seen_msg": {}, "open": {}, "closed": {}, "alerts_today": 0}
jp.spread_credit_mid = lambda *a, **k: 2.75      # stale case -> CAUTION/SKIP
out4 = ec.advise(dict(NORM), "t", "9901", st, under="SPX", legs=LEGS_P,
                 tcredit=4.3, expiry="2026-11-23")
check("advise records a CONFIDENCE ledger row",
      any(r.get("event") == "CONFIDENCE" for r in LEDGER), str(LEDGER[-1:]))
check("advise warns on CAUTION/SKIP",
      any("ENTRY CONFIDENCE" in p for p in PUSHES), str(PUSHES[-1:]))

# advisor errors are silent (verdict empty, no crash)
ec.flow_side = lambda under, minutes=10: 1 / 0   # boom
out5 = ec.check_entry(dict(NORM), "t", under="SPX", legs=LEGS_P,
                      tcredit=4.3, expiry="x")
check("advisor errors never raise -> empty verdict",
      out5["verdict"] == "", str(out5))
ec.flow_side = lambda under, minutes=10: ("BULLISH", {}, None)

# budget: cap respected
ec._budget_take = _REAL_TAKE                      # restore the real one
import json, datetime
ec.BUDGET.write_text(json.dumps(
    {"date": datetime.date.today().isoformat(), "calls": ec.DAILY_CAP}),
    encoding="utf-8")
check("budget: at cap the flow call is skipped",
      ec._budget_take() is False)
ec.BUDGET.unlink()

# ---- source guards ---------------------------------------------------------
src = (pathlib.Path(__file__).parent / "james_pipe.py").read_text(
    encoding="utf-8")
check("source: multileg entry path advises (D153 hook)",
      "_ec.advise(norm" in src)
check("source: single entry path advises (D153 hook)",
      "_ec.advise(card" in src)
check("source: both ENTRY hooks advise and never gate",
      src.count("_ec.advise(") == 2
      and src.count("import entry_confidence as _ec") >= 2)

jp.spread_credit_mid = _RCM
print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
