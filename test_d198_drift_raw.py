"""test_d198_drift_raw.py — the drift gate compares against HIS number (D198).

Incident (2026-11-30, msg 4795): his ask was 9.45, the chain mid 6.20 —
the credit-repair rebased tcredit to the mid, so the drift check compared
the market to ITSELF (0%) and the 34% unfavourable gap went unflagged
(and unfilled-refused). We filled 6.20 and lost on a bounce his cushion
survived. Rules: (1) the drift reference is HIS stated number even after
the repair; (2) a >30% UNFAVOURABLE gap refuses the entry (the D164
chase-guard philosophy applied to the entry price — the edge is gone).

Run: python test_d198_drift_raw.py   (exit 0 = green)
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import entry_confidence as ec      # noqa: E402
import james_pipe as jp             # noqa: E402

FAILS = []


def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)


CREDIT = [{"action": "sell", "strike": 7340.0, "right": "call"},
          {"action": "buy", "strike": 7360.0, "right": "call"}]

# D240 (2026-12-04): the drift re-reads the quote fresh before it can flag —
# the stub must exist BEFORE the first check or the re-read hits the real
# function (no market data in tests) and the gap reads "unverified"
jp.spread_credit_mid = lambda *a, **k: 6.2

# ---- 1. the drift sees HIS number through the repair ----------------------
res = ec.check_entry({"his_credit": 9.45}, "", under="SPXW", legs=CREDIT,
                     tcredit=6.2, expiry=None, mid=6.2)
check("D198: the drift flags the 4795 gap (his 9.45 vs mid 6.20)",
      any("late" in r and "unfavourable" in r for r in res.get("reasons") or []),
      str(res))
res = ec.check_entry({"his_credit": 6.3}, "", under="SPXW", legs=CREDIT,
                     tcredit=6.3, expiry=None, mid=6.5)
check("D198: a sane gap stays clean",
      not any("late" in r for r in res.get("reasons") or []), str(res))

# ---- 2. the door refuses the >30% class (the real confidence module) ------
PLACED, PUSHES, LEDGER = [], [], []
jp.save_state = lambda st: None
jp.push = lambda t, s: PUSHES.append(t)
jp.ledger_row = lambda r: LEDGER.append(r)
jp._load_book = lambda: jp.Book()
jp._save_book = lambda b: None
jp._under_quote = lambda u: 7312.0
jp.spread_credit_mid = lambda *a, **k: 6.2
jp._tradier_close_status = lambda oid: ("filled", 6.2)
jp.time.sleep = lambda s: None
# D243: the D198 chase refusal is an IN-SESSION gate (a shut market queues
# at his number instead) — pin the session open so the refusal is reachable
jp.market_open_now = lambda: True
# hermetic park register: the shared D200 test lane persists across runs and
# the D42 dedupe swallowed this msg9950 park on reruns (no ledger row)
_pkl = jp.HERE / "parking_lot_d198_test.csv"
jp._park_csv_path = lambda: _pkl
jp._PK_SEEN = None
if _pkl.exists():
    _pkl.unlink()
jp.us_session_for_today = lambda: __import__("datetime").date(2026, 11, 30)
jp.us_today = lambda: __import__("datetime").date(2026, 11, 30)


class _FakeTradier:
    venue = "tradier"

    def place(self, rec):
        PLACED.append(rec)
        import james_exec as je
        return je.ExecResult(ok=True, venue="tradier", order_id="T1",
                             reason="stub")


jp._TRADIER = lambda: _FakeTradier()


def door(his, text):
    PLACED.clear(); LEDGER.clear()
    st = {"seen_msg": {}, "open": {}, "closed": {}, "alerts_today": 0,
          "shadow": {}}
    jp.open_multileg_tradier(
        {"instrument": "SPXW", "direction": "short", "entry": 6.2,
         "his_credit": his,
         "spread": {"type": "credit", "legs": [
             {"action": "sell", "strike": 7340.0, "right": "call"},
             {"action": "buy", "strike": 7360.0, "right": "call"}]}},
        text, "9950", st)
    return list(PLACED), list(LEDGER)


pl, led = door(9.45, "Sell SPX 7340C n Buy 7360C n collect $945 to $935 for today")
check("D198: the 4795 shape is REFUSED at the door (>30% unfavourable)",
      not pl, str((len(pl), led[-1:])))
check("D198: the refusal is recorded (the D198 park row)",
      any("D198" in str(r.get("reason", "")) for r in led), str(led[-1:]))

pl, led = door(6.3, "Sell SPX 7340C n Buy 7360C n collect $630 to $640 for today")
check("D198: a sane entry still places (no over-blocking)",
      len(pl) == 1, str((len(pl), led[-1:])))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
