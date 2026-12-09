"""test_d217_tape_pnl.py — the tape-truth P&L column (D217).

The Tradier sandbox FILLS are simulated (2026-12-02: the leg prints carried
noise tails; MU's 'fill' printed 54% under his real $23 entry) so the booked
pnl is venue-model and drifts either way vs the tape (MU booked +110 vs the
tape +477; TL4857 booked -55 vs the tape -370). D217 books a parallel
tape_pnl beside pnl: the entry anchored at HIS stated price (the card,
stashed as tape_entry before the rebase overwrites it), the exit at the
decision mark — D216-capped at the spot-implied bound so a gappy mid cannot
judge the exit either.

Run: python test_d217_tape_pnl.py   (exit 0 = green)
"""
import datetime
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp             # noqa: E402

FAILS = []


def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)


jp.save_state = lambda st: None
jp.push = lambda t, s: None
jp.ledger_row = lambda r: None
jp._lc_finish = lambda *a, **k: None
jp._check_exit_diverge = lambda *a, **k: None
jp.time.sleep = lambda s: None
jp.us_session_for_today = lambda: datetime.date(2026, 12, 2)
# symbol-aware spots: the D133 band rejects a spot implausible vs the
# strikes (a flat 7416 fails MU's 95/130 — "anchor off")
jp._under_quote = lambda u: 110.0 if str(u).upper() == "MU" else 7416.0

LEGS = [[7410.0, "call", "sell"], [7430.0, "call", "buy"]]


def fresh(**kw):
    t = {"id": "T1", "instrument": "SPXW", "direction": "short", "qty": 1,
         "entry": 8.8, "expiry": "2026-12-02", "status": "open_tradier",
         "executor": "tradier", "legs": LEGS, "stop": None, "targets": []}
    t.update(kw)
    return t


# ---- 1. the fill stamps tape_entry = HIS stated price, entry = the fill ---
t = fresh()
jp.rebase_levels(t, 11.30)
check("D217: the rebase keeps the card as tape_entry",
      t.get("tape_entry") == 8.8 and t.get("entry") == 11.3, str(t))

# a CLEAN fill (a real-venue fill at the tape) is its own anchor
t = fresh()
jp.rebase_levels(t, 8.90)
check("D217: the sandbox venue anchors the CARD (D253)",
      t.get("tape_entry") == 8.8, str(t))

# ---- 2. the booking: pnl from the venue fill, tape_pnl from the mark ------
t = fresh(entry=11.3, tape_entry=8.8, _exit_mark=6.0)
st = {"closed": {}, "open": {"T1": t}}
jp.book_tradier_close(t, 8.09, st)
check("D217: pnl books at the honest mark (D246)",
      t.get("pnl") == 530.0, str(t.get("pnl")))
check("D217: tape_pnl is the mark-to-card number",
      t.get("tape_pnl") == 280.0, str(t.get("tape_pnl")))

# ---- 3. the gappy exit mid is capped at the spot-implied bound -----------
# the mark 15.10 > the bound 11.00 (spot 7,416: intrinsic 6 + tv 5) -> the
# tape judges the exit at 11.00, not the gappy 15.10
t = fresh(entry=9.3, tape_entry=7.3, _exit_mark=15.10)
st = {"closed": {}, "open": {"T1": t}}
jp.book_tradier_close(t, 9.85, st)
check("D217: the tape exit is capped at the spot-implied bound",
      t.get("tape_pnl") == -370.0, str(t.get("tape_pnl")))

# ---- 4. the long shape (the MU class): the mark judges the exit ----------
# D235 (2026-12-04): an UNVERIFIABLE mark never sets the tape number — the
# row carries a real structure (a wide call vertical) so the spot-bound can
# verify 27.77 (bound = min(intrinsic+TV, width) = 35 admits it) and the
# long-shape number (+477) still lands.
t = {"id": "T2", "instrument": "MU", "direction": "long", "qty": 1,
     "entry": 10.6, "tape_entry": 23.0, "_exit_mark": 27.77,
     "expiry": "2026-12-04", "status": "open_tradier", "executor": "tradier",
     "legs": [[95.0, "call", "sell"], [130.0, "call", "buy"]],
     "stop": None, "targets": []}
st = {"closed": {}, "open": {"T2": t}}
jp.book_tradier_close(t, 11.70, st)
check("D217: the long tape = his entry to the real mark (+477)",
      t.get("tape_pnl") == 477.0, str(t.get("tape_pnl")))
check("D217: the honest booking judges at the mark (D246)",
      t.get("pnl") == 1717.0, str(t.get("pnl")))

# ---- 5. fallbacks: no mark -> the fill; no tape_entry -> the entry --------
t = fresh(entry=11.3, tape_entry=8.8)
st = {"closed": {}, "open": {"T1": t}}
jp.book_tradier_close(t, 8.09, st)
check("D217: no decision mark -> the tape falls back to the fill",
      t.get("tape_pnl") == 71.0, str(t.get("tape_pnl")))
t = fresh(entry=11.3)
st = {"closed": {}, "open": {"T1": t}}
jp.book_tradier_close(t, 8.09, st)
check("D217: no tape_entry -> the tape anchors at the booked entry",
      t.get("tape_pnl") == 321.0, str(t.get("tape_pnl")))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
