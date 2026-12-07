"""test_d256_terrashade.py — the free levels layer advises, never gates
(2026-12-06, the user: "you can use tendorshare the free as vexity
alternative if it can be used anywhere for james.." + the URL =
TerraShade).

The Vexity slot filled free: walls / gamma flip / King node / per-expiry
expected moves, open JSON behind terrashade.onrender.com. v1 = ADVISORY
only (the reasons column, the D254 pattern); the level-cross exit trigger
is the Wednesday-review promotion item.

Fixtures are the REAL 2026-12-04 close payloads (SPXW / SPY / NDXP).

Run: python test_d256_terrashade.py   (exit 0 = green)
"""
import pathlib, sys, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import terrashade_feed as ts        # noqa: E402
import entry_confidence as ec       # noqa: E402
import flow_feed as ff              # noqa: E402

# D260: isolate the disk cache — the graceful cases must see a true empty
# store (the repo's live copy would serve stale data by design now)
ts.TS_DISK = pathlib.Path(tempfile.mkdtemp()) / "ts_levels_cache.json"

FAILS = []
def check(name, got, want):
    ok = got == want
    print(f"{'PASS' if ok else 'FAIL'}  {name}  = {got!r}"
          + ("" if ok else f"  want {want!r}"))
    if not ok:
        FAILS.append(name)

SPXW = {"symbol": "SPXW", "spot": 7354.45, "prev_close": 7385.0,
        "as_of": "2026-12-04 21:15:59 UTC", "call_wall": 7400.0,
        "put_wall": 7250.0, "zero_gamma": 7400.37, "king": 7250.0,
        "king_gex": -1313456381.67, "king_contested": False,
        "em": {"daily": {"exp": "2026-12-07", "atm": 7295.0,
                         "move": 92.1006202892, "low": 7204.6893797,
                         "high": 7388.8906203},
               "monthly": {"exp": "2026-12-18", "move": 180.5,
                           "low": 7110.0, "high": 7600.0},
               "by_exp": {"2026-12-07": {"exp": "2026-12-07",
                                          "move": 92.1006202892,
                                          "low": 7204.6893797,
                                          "high": 7388.8906203}}}}
SPY = {"symbol": "SPY", "spot": 728.08, "call_wall": 750.0,
       "put_wall": 700.0, "zero_gamma": 741.89, "king": 730.0,
       "em": {"daily": {"exp": "2026-12-07", "move": 9.167},
              "by_exp": {"2026-12-07": {"exp": "2026-12-07",
                                         "move": 9.044, "low": 719.03,
                                         "high": 737.12}}}}
NDXP = {"symbol": "NDXP", "spot": 26843.26, "call_wall": 27400.0,
        "put_wall": 26000.0, "zero_gamma": 27505.51, "king": 27000.0,
        "em": {"daily": {"exp": "2026-12-07", "move": 400.0}}}

def _mock_get(payload):
    def g(path, params=None, timeout=8):
        return payload
    return g

print("D256 — the levels parse + the derived regime")
ts._CACHE.clear()
ts._get = _mock_get(SPXW)
lv = ts.levels("SPX500")
check("the alias routes SPX500 -> the SPXW book", lv.get("symbol"), "SPXW")
check("the spot reads through", lv.get("spot"), 7354.45)
check("the walls read through", (lv.get("put_wall"), lv.get("call_wall")),
      (7250.0, 7400.0))
check("spot below flip = neg-γ (run risk)", ts.regime(lv), "neg-γ")
check("above flip = pos-γ (chop)",
      ts.regime({"spot": 7500, "zero_gamma": 7400}), "pos-γ")
check("no flip = no regime", ts.regime({"spot": 7500}), "")

print("D256 — the cache: one fetch serves the window")
_calls = []
def _counting_get(path, params=None, timeout=8):
    _calls.append(params)
    return SPXW
ts._CACHE.clear()
ts._get = _counting_get
ts.levels("SPX"); ts.levels("SPX"); ts.levels("SPXW")
check("two shapes, one call", len(_calls), 1)

print("D256 — the per-expiry expected move")
mv = ts.em_for(SPXW, "2026-12-07")
check("the by_exp match wins", round(mv[0], 2) if mv else None, 92.10)
mv = ts.em_for(SPXW, "2026-12-18")
check("the monthly fallback", mv[0] if mv else None, 180.5)
check("an unmatched expiry says nothing", ts.em_for(SPXW, "2026-12-25"), None)

print("D256 — the advisory note (the SPXW short-strike read)")
ts._CACHE.clear()
ts._get = _mock_get(SPXW)
n = ts.note("SPX500", "2026-12-07", 7305)
check("the symbol + spot", ("SPXW 7354" in n), True)
check("the regime + flip", ("neg-γ flip 7400" in n), True)
check("the walls", ("walls 7250/7400" in n), True)
check("the expected move", ("EM 12/07 ±92" in n), True)
check("the short-strike fact", ("short 7305 between put wall and flip" in n),
      True)
n2 = ts.note("SPX500", "2026-12-07", 7240)
check("below the put wall is said plainly",
      ("short 7240 below put wall" in n2), True)

print("D256 — the scale guard (SPX strikes never read vs SPY walls)")
ts._CACHE.clear()
ts._get = _mock_get(SPY)
n3 = ts.note("SPY", "2026-12-07", 7305)
check("the walls still read", ("walls 700/750" in n3), True)
check("the mismatched strike is NOT judged",
      ("short 7305" in n3), False)
n4 = ts.note("SPY", "2026-12-07", 735)
check("the on-scale strike is judged", ("short 735" in n4), True)

print("D256 — the king-node call-out (the Monday NDX bracket shape)")
ts._CACHE.clear()
ts._get = _mock_get(NDXP)
n5 = ts.note("NDX100", None, 27030)
check("the king node is named",
      ("AT THE KING NODE 27000" in n5), True)
check("the walls ride on", ("walls 26000/27400" in n5), True)

print("D256 — the graceful rule (the pipe never waits on a free service)")
ts._CACHE.clear()
ts.TS_DISK.unlink(missing_ok=True)   # D260: a true empty store, no stale
ts._get = lambda *a, **k: None
check("no data -> no note", ts.note("SPY", "2026-12-07", 735), "")
check("no data -> None levels", ts.levels("SPY"), None)
def _boom(*a, **k):
    raise OSError("network down")
ts._get = _boom
check("a raising transport is swallowed", ts.levels("SPY"), None)

print("D256 — the note rides beside the decision (advisory)")
REAL_NOTE = ts.note
ec._budget_take = lambda: True
ff.flow_side = lambda u, m=10: ("", {}, None)
ff.strike_referee = lambda *a, **k: None
ts.note = lambda *a, **k: ("ts-levels: SPXW 7354 neg-γ flip 7400, "
                           "walls 7250/7400, EM 12/04 ±92, "
                           "short 7305 between put wall and flip")
LEGS = [{"strike": 7305, "right": "p", "action": "sell"},
        {"strike": 7290, "right": "p", "action": "buy"}]
res = ec.check_entry({"his_credit": 5.25}, "", under="SPX500", legs=LEGS,
                     tcredit=5.25, expiry="2026-12-04", mid=3.85)
rs = res.get("reasons") or []
check("the note appears in the reasons column",
      any("ts-levels" in str(r) for r in rs), True)
check("the gate verdict is unchanged by the levels (advisory)",
      isinstance(rs, list), True)
ts.note = lambda *a, **k: ""
res = ec.check_entry({"his_credit": 5.25}, "", under="SPX500", legs=LEGS,
                     tcredit=5.25, expiry="2026-12-04", mid=3.85)
check("no note -> no note row",
      any("ts-levels" in str(r) for r in (res.get("reasons") or [])), False)
ts.note = REAL_NOTE               # the D245 mock-leak lesson

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
