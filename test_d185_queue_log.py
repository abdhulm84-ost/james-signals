"""test_d185_queue_log.py — the market-shut note logs ONCE (D185).

The pending-entry block guarded its log with status != "queued" — but the
status is never set to "queued", so the guard was dead: every manage cycle
re-logged "opt entry queued (market shut)" (212+ copies in the weekend log).
A dedicated flag logs it once; the resting behaviour (continue, no venue
calls, no duplicate orders) is unchanged.

Run: python test_d185_queue_log.py   (exit 0 = green)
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


LOGS, PUSHES, ROWS = [], [], []
jp.save_state = lambda st: None
jp.push = lambda t, s: PUSHES.append(t)
jp.ledger_row = lambda r: ROWS.append(r)
jp.log = lambda m: LOGS.append(str(m))
jp.market_open_now = lambda: False          # the shut state under test
jp._tradier_close_status = lambda oid: ("Working", None)
jp.spread_mark = lambda t: None
jp.time.sleep = lambda s: None


class _T:
    venue = "tradier"

    def cancel(self, oid):
        return True, ""


jp._TRADIER = lambda: _T()

st = {"seen_msg": {}, "closed": {}, "alerts_today": 0, "shadow": {},
      "open": {"OP1": {"id": "OP1", "instrument": "UNG 10C 12-02",
                       "symbol": "UNG", "status": "pending",
                       "executor": "tradier", "direction": "long",
                       "qty": 1, "entry": 0.25, "stop": 0.15,
                       "targets": [0.45], "expiry": "2026-12-02",
                       "order_id": "42161040", "opt_id": "UNG 261202C00010000",
                       "opened": time.time(), "confidence": 60,
                       "horizon": "swing", "rationale": "x"}}}

jp.manage_once(st)
jp.manage_once(st)
jp.manage_once(st)

queued = [m for m in LOGS if "entry queued (market shut)" in m]
check("D185: the market-shut note logs ONCE across three manage cycles",
      len(queued) == 1, str(len(queued)))
check("D185: the position stays pending (resting, no venue calls)",
      st["open"].get("OP1", {}).get("status") == "pending",
      str(st.get("open", {}).get("OP1", {}).get("status")))
check("D185: the fill_note still carries the resting message",
      "market shut" in str(st["open"].get("OP1", {}).get("fill_note")),
      str(st.get("open", {}).get("OP1", {}).get("fill_note")))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
