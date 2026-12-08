"""test_d262_alpaca_fill_iface.py — the fill truth is visible again
(2026-12-09, the morning review's "unknown column": the venue switch to
Alpaca (D202) left the executor WITHOUT order_fill/place_stock — every
fill recheck raised AttributeError, the swallow returned (None, None),
and three REAL filled positions aged as 'pending_entry' with a blank
P&L while the day actually settled +$770 on them).

Run: python test_d262_alpaca_fill_iface.py   (exit 0 = green)
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import alpaca_exec                  # noqa: E402

FAILS = []
def check(name, got, want):
    ok = got == want
    print(f"{'PASS' if ok else 'FAIL'}  {name}  = {got!r}"
          + ("" if ok else f"  want {want!r}"))
    if not ok:
        FAILS.append(name)

ex = alpaca_exec.AlpacaOptionsExecutor()

print("D262 — order_fill exists and maps the alpaca response")
calls = []
def _call(method, path, body=None):
    calls.append((method, path))
    return {"ok": True, "status": 200,
            "data": {"status": "filled", "filled_avg_price": "7.1000"}}
ex._call = _call
st, px = ex.order_fill("df37d1ea")
check("the status reads", st, "filled")
check("the fill price reads (abs)", px, 7.1)
check("the GET path is the order path", calls[0][1], "/orders/df37d1ea")

print("D262 — the failure shape matches the tradier contract")
ex._call = lambda *a, **k: {"ok": False, "status": 404}
check("the failure returns (None, None)", ex.order_fill("x"), (None, None))

print("D262 — the partial/zero fill shapes")
ex._call = lambda *a, **k: {"ok": True, "status": 200,
                            "data": {"status": "partially_filled",
                                     "filled_avg_price": None}}
check("a partial with no price -> (status, None)",
      ex.order_fill("x"), ("partially_filled", None))

print("D262 — place_stock returns the ExecResult contract")
ex._call = lambda method, path, body=None: (
    {"ok": True, "status": 200, "data": {"id": "a1b2", "status": "new"}}
    if method == "POST" else {"ok": False})
r = ex.place_stock("SPY", "buy", 1)
check("the ok flag", getattr(r, "ok", None), True)
check("the order id", getattr(r, "order_id", None), "a1b2")
ex._call = lambda *a, **k: {"ok": False, "reason": "rejected"}
r = ex.place_stock("SPY", "buy", 1)
check("the reject path", getattr(r, "ok", None), False)

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
