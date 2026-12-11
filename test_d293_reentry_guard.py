"""test_d293_reentry_guard.py — D299: a filled order is booked, never
re-entered (2026-12-11, the META 12-07 double-entry autopsy).

The judge's reprice used to cancel + re-place over a fill it could not see.
Even with fill-reads working, the cancel can RACE a fill (the D173 class).
Rule: after the cancel attempt, re-verify the fill; if it filled, book it
and stop — no second entry.

Also pins the user's 1-lot sizing rule (2026-12-11).

Run: python test_d293_reentry_guard.py   (exit 0 = green)
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp  # noqa: E402

FAILS = []


def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)


jp.log = lambda m: None
jp.save_state = lambda s: None
jp.push = lambda t, s: None
jp.ledger_row = lambda r: None
jp._lc_finish = lambda *a, **k: None
jp._place_tpo = lambda t, st: None
jp.market_open_now = lambda: True
jp.rebase_levels = lambda t, f: None


class _FE:
    def __init__(self):
        self.placed = []
        self.cancelled = []
        self.fill = ("filled", 15.60)      # the order FILLED (the META shape)

    def place(self, rec):
        self.placed.append(rec)

        class R:
            ok, order_id, reason = True, "new-1", "placed"
        return R()

    def cancel(self, oid):
        self.cancelled.append(oid)
        return True, ""

    def order_fill(self, oid):
        return self.fill


fe = _FE()
jp._TRADIER = lambda: fe
jp._venue_exec = lambda t: fe
jp._close_status = lambda t: fe.order_fill((t or {}).get("close_order_id"))
jp._tradier_close_status = lambda oid: fe.order_fill(oid)

# ---- 1. the META shape: the reprice finds the fill -> book, never re-enter
t = {"id": "M1", "direction": "long", "entry": 15.45, "status": "pending_entry",
     "order_id": "a55e697c", "opt_id": "META 261209C00650000",
     "opt_underlying": "META", "opt_expiry": "2026-12-09", "expiry": "2026-12-09",
     "qty": 1, "instrument": "META 650C 12-09", "symbol": "META"}
st = {"open": {"M1": t}, "closed": {}}
fe.placed.clear()
fe.fill = ("filled", 15.60)
jp._d257_reprice(t, 15.45, st)
check("a filled order at the reprice cancel is BOOKED (no second entry)",
      not fe.placed and t.get("status") == "open_tradier"
      and "D299" in str(t.get("fill_note")),
      f"placed={fe.placed} status={t.get('status')} note={t.get('fill_note')}")

# ---- 2. no fill -> the reprice proceeds (the market genuinely moved)
t2 = {"id": "M2", "direction": "long", "entry": 15.0, "status": "pending_entry",
      "order_id": "old-2", "opt_id": "META 261209C00650000",
      "opt_underlying": "META", "opt_expiry": "2026-12-09", "expiry": "2026-12-09",
      "qty": 1, "symbol": "META"}
st2 = {"open": {"M2": t2}, "closed": {}}
fe.placed.clear()
fe.fill = ("canceled", None)
jp._d257_reprice(t2, 15.45, st2)
check("an unfilled order still re-prices (the judge keeps its function)",
      len(fe.placed) == 1, str(fe.placed))

# ---- 3. the user's sizing rule (2026-12-11): 1 lot until the proof period
import json as _json  # noqa: E402
_cfg = _json.loads((pathlib.Path(__file__).parent / "config.json")
                   .read_text(encoding="utf-8"))
check("sizing default is 1 lot (the user's rule, 2026-12-11)",
      _cfg.get("lots_per_trade") == 1 and _cfg.get("max_qty") == 1,
      f"lots={_cfg.get('lots_per_trade')} max_qty={_cfg.get('max_qty')}")

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
