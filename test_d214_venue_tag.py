"""test_d214_venue_tag.py — the close routes to the trade's own venue (D214).

After the Alpaca failover, the book is MIXED: COIN holds on Alpaca (the
first Alpaca fill) while the new trades sit on Tradier (the new sandbox).
Without the per-trade tag, an exit routes by CONFIG and misroutes
COIN's close to a venue that never held it. Rule: each trade remembers
its venue; the close/status/cancel route there.

Run: python test_d214_venue_tag.py   (exit 0 = green)
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import alpaca_exec                  # noqa: E402
import james_pipe as jp             # noqa: E402

FAILS = []


def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)


CLOSED = []


class _FakeTradier:
    venue = "tradier"

    def close(self, t, limit_price=None, qty=None):
        CLOSED.append(("tradier", t.get("id")))
        import james_exec as je
        return je.ExecResult(ok=True, venue="tradier", order_id="T1",
                             reason="stub")

    def cancel(self, oid):
        CLOSED.append(("tradier-cancel", oid))
        return True, "ok"


class _FakeAlpaca:
    venue = "alpaca"

    def close(self, t, limit_price=None, qty=None):
        CLOSED.append(("alpaca", t.get("id")))
        import james_exec as je
        return je.ExecResult(ok=True, venue="alpaca", order_id="A1",
                             reason="stub")

    def cancel(self, oid):
        CLOSED.append(("alpaca-cancel", oid))
        return True, "ok"

    def _call(self, *a, **k):
        return {"ok": True, "data": {"status": "filled", "filled_avg_price": 4.5}}

    def order_fill(self, oid):
        # the D265 venue-conformance contract — the fill-check reads this
        return "filled", 4.5


jp._TRADIER = lambda: _FakeTradier()
alpaca_exec.AlpacaOptionsExecutor = _FakeAlpaca
jp.save_state = lambda st: None
jp.push = lambda t, s: None
jp.market_open_now = lambda: True   # D288 fixture: close-path checks are in-session
jp.ledger_row = lambda r: None
jp.time.sleep = lambda s: None
jp.spread_credit_mid = lambda *a, **k: 6.2
jp._load_book = lambda: jp.Book()
jp._save_book = lambda b: None

# ---- 1. the venue routing -------------------------------------------------
t = {"id": "C1", "venue": "alpaca", "instrument": "COIN", "direction": "long",
     "entry": 4.5, "status": "open_tradier", "executor": "tradier", "qty": 1,
     "opt_id": "COIN 261204C00110000", "expiry": "2026-12-18"}
CLOSED.clear()
jp.close_trade(dict(t), 0, "test", {})
check("D214: an alpaca-tagged trade closes on ALPACA",
      CLOSED and CLOSED[0][0] == "alpaca", str(CLOSED))

t2 = {"id": "T1", "instrument": "SPXW", "direction": "short", "entry": 7.6,
      "status": "open_tradier", "executor": "tradier", "qty": 1,
      "legs": [[7395.0, "call", "sell"], [7410.0, "call", "buy"]]}
CLOSED.clear()
jp.close_trade(dict(t2), 0, "test", {})
check("D214: an untagged/Tradier trade closes on TRADIER (fail-safe)",
      CLOSED and CLOSED[0][0] == "tradier", str(CLOSED))

# ---- 2. the status routing ------------------------------------------------
s, f = jp._close_status({"close_order_id": "A123", "venue": "alpaca"})
check("D214: the alpaca fill-check reads the ALPACA order record",
      s == "filled" and f == 4.5, str((s, f)))
jp._tradier_close_status = lambda oid: ("canceled", None)
s, f = jp._close_status({"close_order_id": "T9", "venue": "tradier"})
check("D214: the tradier fill-check reads Tradier",
      s == "canceled", str((s, f)))

# ---- 3. the cancel routing ------------------------------------------------
CLOSED.clear()
jp._cancel_entry({"id": "C2", "venue": "alpaca", "order_id": "A9",
                  "instrument": "COIN"}, "test", {})
check("D214: the cancel routes to the trade's venue",
      any(x[0] == "alpaca-cancel" for x in CLOSED), str(CLOSED))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
