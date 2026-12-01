"""test_d201_close_backoff.py — a rejecting venue never spams closes (D201).

Incident (2026-12-01): the market shut + the sandbox's dying day rejected
every close — and the D137 ladder re-sent them every cycle. The Tradier UI
filled with dozens of REJECTED orders (0 filled; nothing lost, but the
venue hammered and the board unreadable). Rule: a rejected close sets a
30-minute backoff; close_trade refuses to re-send inside it; the open (or
a healthy venue) resumes naturally.

Run: python test_d201_close_backoff.py   (exit 0 = green)
"""
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp          # noqa: E402

FAILS = []


def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)


ATTEMPTS = []
jp.save_state = lambda st: None
jp.push = lambda t, s: None
jp.ledger_row = lambda r: None
jp._load_book = lambda: jp.Book()
jp._save_book = lambda b: None
jp.time.sleep = lambda s: None


class _FakeTradier:
    venue = "tradier"

    def close(self, t, limit_price=None, qty=None):
        ATTEMPTS.append(t.get("id"))
        import james_exec as je
        return je.ExecResult(ok=False, venue="tradier", order_id=None,
                             reason="the venue is closed")

    def place(self, rec):
        import james_exec as je
        return je.ExecResult(ok=True, venue="tradier", order_id="T1",
                             reason="stub")


jp._TRADIER = lambda: _FakeTradier()
jp.spread_credit_mid = lambda *a, **k: 6.2
jp._tradier_close_status = lambda oid: ("rejected", None)

T = {"id": "T1", "instrument": "SPXW", "direction": "short", "entry": 3.8,
     "status": "open_tradier", "executor": "tradier", "qty": 1,
     "legs": [[7340.0, "call", "sell"], [7350.0, "call", "buy"]]}

# ---- 1. the reject sets the backoff ---------------------------------------
st = {"seen_msg": {}, "open": {"T1": dict(T)}, "closed": {},
      "alerts_today": 0}
t = st["open"]["T1"]
t["close_order_id"] = "X1"
jp.check_tradier_close(t, st)
check("D201: a rejected close arms the 30-min backoff",
      t.get("_close_retry_at", 0) > time.time(), str(t.get("_close_retry_at")))

# ---- 2. close_trade refuses to re-send inside the window ------------------
ATTEMPTS.clear()
jp.close_trade(dict(t), 0, "retry", st)
check("D201: the ladder's re-send is refused inside the backoff",
      not ATTEMPTS, str(ATTEMPTS))

# ---- 3. the open resumes it ------------------------------------------------
t2 = dict(T)
t2["_close_retry_at"] = time.time() - 1
ATTEMPTS.clear()
jp.close_trade(t2, 0, "retry at the open", st)
check("D201: once the backoff expires the close attempts again",
      len(ATTEMPTS) == 1, str(ATTEMPTS))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
