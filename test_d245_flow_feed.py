"""test_d245_flow_feed.py — the UW flow feed + the flow-confidence column
(2026-12-04, the sub landed: "yep wire it i have api key now").

The feed reads the UW trade tape (ask/bid/mid tagged) into the same
(side, detail, age) contract as the LSE flow_side, leads when keyed, and
NEVER blocks a trade (no key / no network -> ("", {}, None)).

Run: python test_d245_flow_feed.py   (exit 0 = green)
"""
import datetime
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import entry_confidence as ec       # noqa: E402
import flow_feed as ff              # noqa: E402

FAILS = []
def check(name, got, want):
    ok = got == want
    print(f"{'PASS' if ok else 'FAIL'}  {name}  = {got!r}"
          + ("" if ok else f"  want {want!r}"))
    if not ok:
        FAILS.append(name)

ff.FLOW_BUDGET = pathlib.Path(sys.argv[0]).parent / "_test_flow_budget.json"

def use_key(k):
    ff._key = lambda: k
    ff._CACHE.clear()

def use_rows(rows):
    hits = []
    def _get(path, params=None, timeout=8):
        hits.append(path)
        return {"data": rows}
    ff.uw_get = _get
    ff._CACHE.clear()          # each case starts cold (the 60s cache)
    return hits

print("D245 — the graceful rule: the flow never blocks a trade")
use_key("")
check("no key: unknown side", ff.flow_side("SPX500"), ("", {}, None))

print("D245 — the ask/bid/mid tagged read")
use_key("k")
_fresh = datetime.datetime.now(datetime.timezone.utc).strftime(
    "%Y-%m-%dT%H:%M:%SZ")
use_rows([{"premium": "50000", "option_type": "call", "side": "ask",
           "timestamp": _fresh}])
s, d, a = ff.flow_side("SPXW")
check("call@ask = BULLISH", s, "BULLISH")
check("the detail carries the source", d.get("src"), "uw")
use_rows([{"premium": "50000", "option_type": "put", "side": "ask"}])
check("put@ask = BEARISH", ff.flow_side("SPY")[0], "BEARISH")
use_rows([{"premium": "30000", "option_type": "call", "side": "ask"},
          {"premium": "25000", "option_type": "call", "side": "bid"}])
check("tagged split 30/25 = MIXED", ff.flow_side("SPY")[0], "MIXED")
use_rows([{"premium": "40000", "option_type": "put", "side": "bid"},
          {"premium": "1000", "option_type": "call", "side": "mid"}])
check("put@bid = BULLISH (mid splits neutral)",
      ff.flow_side("SPY")[0], "BULLISH")

print("D245 — the call/put 1.5x fallback (no tags)")
use_rows([{"premium": "100000", "option_type": "call"},
          {"premium": "40000", "option_type": "put"}])
check("calls 100k / puts 40k = BULLISH", ff.flow_side("SPY")[0], "BULLISH")
use_rows([{"premium": "50000", "option_type": "call"},
          {"premium": "48000", "option_type": "put"}])
check("50/48 inside the threshold = MIXED", ff.flow_side("SPY")[0], "MIXED")

print("D245 — the minutes window (the read layer filters the fetch)")
fresh = datetime.datetime.now(datetime.timezone.utc).strftime(
    "%Y-%m-%dT%H:%M:%SZ")
use_rows([{"premium": "100000", "option_type": "call",
           "timestamp": "2026-12-04T00:00:00Z"},          # stale, outside
          {"premium": "40000", "option_type": "put",
           "timestamp": fresh}])
check("stale rows leave the 10-minute window",
      ff.flow_side("SPY", minutes=10)[0], "BEARISH")

print("D245 — the budget cache (one network hit per ticker per minute)")
hits = use_rows([{"premium": "100000", "option_type": "call"}])
ff._CACHE.clear()
ff.flow_side("SPY")
ff.flow_side("SPY")
check("two reads, one request", len(hits), 1)

print("D245 — the entry gate reads the feed (the flow-confidence column)")
ff.flow_side = lambda u, m=10: ("BULLISH", {"src": "uw", "prints": 3}, 5)
ec._budget_take = lambda: True
res = ec.check_entry({"his_credit": 4.40}, "", under="SPXW",
                     legs=[{"strike": 7380, "right": "c", "action": "sell"},
                           {"strike": 7390, "right": "c", "action": "buy"}],
                     tcredit=4.40, expiry="2026-12-04", mid=4.40)
check("the flow reason lands in the entry read",
      any("flow " in str(r) for r in (res.get("reasons") or [])), True)

print("D245 — the ticker map")
check("SPXW -> SPX", ff.uw_ticker("SPXW"), "SPX")
check("SPY -> SPY", ff.uw_ticker("SPY"), "SPY")

try:
    (pathlib.Path(sys.argv[0]).parent / "_test_flow_budget.json").unlink()
except Exception:
    pass
print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
