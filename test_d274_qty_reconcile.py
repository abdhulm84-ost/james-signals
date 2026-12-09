"""test_d274_qty_reconcile.py — the fill ticket vs the positions table
(2026-12-10, the 5043/5045 question: the ticket showed 5 lots while the
snapshot booked 15).

D274: the vision prompt states the qty COLUMN explicitly (the small signed
integer — never the dollar columns) and the fill ticket becomes the
reconciling evidence — when the table's qty disagrees with the recorded
fills the delta is LOUD (the note rides the BOOK SNAPSHOT), never silent.

Run: python test_d274_qty_reconcile.py   (exit 0 = green)
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp                     # noqa: E402

FAILS = []


def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)


# ---- the ticket recorder -------------------------------------------
st = {"seen_msg": {}, "open": {}, "closed": {}, "alerts_today": 0}
ticket = {"underlying": "DRAM", "expiry": "2026-12-09", "strikes": [41.5],
          "fill_price": 0.40, "qty": 5, "credit": None}
jp._record_fill_ticket(ticket, st)
key = str(("DRAM", "2026-12-09", (41.5,)))
check("a fill ticket records its qty", (st.get("fill_tickets") or {}).get(key) == 5,
      str(st.get("fill_tickets")))
jp._record_fill_ticket(ticket, st)
check("a second ticket ACCUMULATES (the scaled-in fills)",
      (st.get("fill_tickets") or {}).get(key) == 10, str(st.get("fill_tickets")))
screen = {"positions": [{"underlying": "DRAM", "strikes": [41.5], "qty": 15}],
          "qty": 15, "fill_price": 1.5}
jp._record_fill_ticket(screen, st)
check("a positions SCREEN is not a fill ticket",
      (st.get("fill_tickets") or {}).get(key) == 10, str(st.get("fill_tickets")))

# ---- the reconciliation note in the snapshot ------------------------
jp.save_state = lambda s: None
jp.push = lambda t, s: None
jp.ledger_row = lambda r: None
jp._save_book = lambda b: None
jp._load_book = lambda: jp.Book()
PUSHES = []
jp.push = lambda t, s: PUSHES.append(t)

st2 = {"seen_msg": {}, "open": {}, "closed": {}, "alerts_today": 0,
       "fill_tickets": {str(("DRAM", "2026-12-09", (41.5,))): 5.0}}
f = {"positions": [{"underlying": "DRAM", "instrument": "DRAM 41.500 C",
                    "strikes": [41.5], "qty": 15, "expiry": "2026-12-09",
                    "pnl": 225.0, "structure": "single"}]}
jp.portfolio_capture(f, "5045", st2)
check("the qty disagreement surfaces a note",
      any("qty note" in p and "table 15" in p for p in PUSHES), str(PUSHES)[:220])

PUSHES.clear()
st3 = {"seen_msg": {}, "open": {}, "closed": {}, "alerts_today": 0,
       "fill_tickets": {str(("DRAM", "2026-12-09", (41.5,))): 15.0}}
jp.portfolio_capture(f, "9002", st3)
check("an agreed qty stays quiet",
      not any("qty note" in p for p in PUSHES), str(PUSHES)[:220])

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)