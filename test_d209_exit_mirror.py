"""test_d209_exit_mirror.py — his exit cancels the stale mirrors (D209,
the option-A carve the user chose 2026-12-02).

The D67 rule ("exits never cancel unfilled entries") was a scar from msg
4271 (an exit cancelled two unfilled SPX entries; one would have won
~$3,560). But the same rule let stale MIRRORS rest behind closed plays
(TL4762, TL4767, and the 2026-12-01 queue of 8). The user's option A:
his exit closes the play — the mirrors resting behind it are cancelled
and booked zero. The 4271 missed-win is the accepted cost at the qty-1
ceiling ("a wrong trade is worse than a missed one"). The explicit
'cancel/abandon' instruction path is unchanged.

Run: python test_d209_exit_mirror.py   (exit 0 = green)
"""
import datetime
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp          # noqa: E402

FAILS = []


def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)


CANCELLED, LEDGER, PUSHES, PLACED = [], [], [], []
jp.save_state = lambda st: None
jp.push = lambda t, s: PUSHES.append(t)
jp.ledger_row = lambda r: LEDGER.append(r)
jp.time.sleep = lambda s: None
jp._load_book = lambda: jp.Book()
jp._save_book = lambda b: None
jp._under_quote = lambda u: 7312.0
jp.spread_credit_mid = lambda *a, **k: 6.2
jp.spread_mark = lambda t: 6.2
jp._tradier_close_status = lambda oid: ("canceled", None)
jp.us_session_for_today = lambda: datetime.date(2026, 12, 2)
jp.us_today = lambda: datetime.date(2026, 12, 2)


class _FakeTradier:
    venue = "tradier"

    def cancel(self, oid):
        CANCELLED.append(oid)
        return True, "cancelled"

    def close(self, t, limit_price=None, qty=None):
        PLACED.append(("close", t.get("id")))
        import james_exec as je
        return je.ExecResult(ok=True, venue="tradier", order_id="T9",
                             reason="stub")

    def place(self, rec):
        import james_exec as je
        return je.ExecResult(ok=True, venue="tradier", order_id="T8",
                             reason="stub")


jp._TRADIER = lambda: _FakeTradier()

PEND = {"id": "M1", "msg_id": "4832", "instrument": "SPXW",
        "direction": "short", "entry": 7.6, "expiry": "2026-12-02",
        "status": "pending_entry", "executor": "tradier", "qty": 1,
        "order_id": "ORD1", "legs": [[7395.0, "call", "sell"],
                                     [7410.0, "call", "buy"]]}
FILLED = {"id": "F1", "msg_id": "4786", "instrument": "SPXW",
          "direction": "short", "entry": 7.6, "expiry": "2026-12-02",
          "status": "open_tradier", "executor": "tradier", "qty": 1,
          "legs": [[7335.0, "call", "sell"], [7350.0, "call", "buy"]]}


def run(text, book):
    CANCELLED.clear(); LEDGER.clear(); PUSHES.clear(); PLACED.clear()
    st = {"seen_msg": {}, "open": book, "closed": {}, "alerts_today": 0,
          "shadow": {}}
    norm = {"instrument": "SPXW"}
    jp.handle_exit_update("exit", norm, "9991", st, text=text)
    return st


# ---- 1. the option-A carve: the pending mirror dies ------------------------
# D209 needs a MIRROR = the SAME structure+expiry resting behind the CLOSED
# play (D237: a different-structure rest is a separate play and stays), and
# the sweep is an IN-SESSION act (D243: after-hours a rest is a standing
# order for the open — a recap never sweeps it). The contract: exit closes
# the filled play and cancels its mirror at the venue, booking zero.
jp.market_open_now = lambda: True
MIRROR = dict(PEND, legs=[[7335.0, "call", "sell"], [7350.0, "call", "buy"]])
st = run("Pl book gains on SPX Bear calls",
         {"F1": dict(FILLED), "M1": dict(MIRROR)})
check("D209: his exit CANCELS the pending mirror (the venue order)",
      CANCELLED == ["ORD1"], str(CANCELLED))
check("D209: the mirror books zero (the TL4762 outcome)",
      st["closed"].get("M1", {}).get("pnl") == 0.0
      and "D209" in str(st["closed"].get("M1", {}).get("fill_note", "")),
      str(st["closed"].get("M1")))
check("D209: the ledger records the mirror cancel",
      any("D209" in str(r.get("reason", "")) for r in LEDGER),
      str([r.get("reason") for r in LEDGER][-2:]))

# ---- 2. a FILLED position still closes normally (no regression) -----------
st = run("Pl book gains on SPX Bear calls", {"F1": dict(FILLED)})
check("D209: the filled position still takes the close path",
      any(p[0] == "close" for p in PLACED), str(PLACED))

# ---- 3. the explicit cancel words keep their path -------------------------
CANCELLED.clear()
st = run("cancel the pending SPX entries please", {"M1": dict(PEND)})
check("D209: an explicit cancel instruction is untouched (no D209 note)",
      all("D209" not in str(r.get("reason", "")) for r in LEDGER),
      str([r.get("reason") for r in LEDGER][-2:]))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
