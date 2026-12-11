"""test_d291_battery.py — the 2026-12-11 full-stack scan battery (P0).

Pins the ten test gaps the three audits found, plus the D290 reader netting:
1.  composite order-id fan-out (cancel/status/quantity) — the live-storm root;
2.  package order_fill aggregation (all-filled = net premium; partial != full);
3.  a FILLED TPO books the exit (the +20% rule banks);
4.  any exit booking cancels the resting TPO (no double-close);
5.  exact status gates (PARTIALLY_FILLED never books as complete);
6.  a PAST-DTE contract routes to settle during market hours (no storm);
7.  cancel-fail never voids / never pops the id (D173/D297);
8.  the debit-structure settle sign;
9.  trim booking (close_qty survives placement);
10. signals.csv trade_id join;
11. the D294 fill-time gate (net <25% of called = dead vehicle -> flatten);
12. the reader books the NET of leg fills (never one leg's price).

Run: python test_d291_battery.py   (exit 0 = green)
"""
import datetime
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import alpaca_exec  # noqa: E402
import james_pipe as jp  # noqa: E402

FAILS = []


def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)


jp.log = lambda m: None
jp.save_state = lambda s: None
jp.push = lambda t, s: None
_REAL_LEDGER_ROW = jp.ledger_row        # kept for the trade_id join check
_REAL_PLACE_TPO = jp._place_tpo         # kept for the TPO-fill check
jp.ledger_row = lambda r: None
jp._lc_finish = lambda *a, **k: None
jp.market_open_now = lambda: True
jp._session_closed_now = lambda: False
jp.us_today = lambda: datetime.date(2026, 12, 11)
jp._anchor_spot = lambda *a, **k: None
jp.spread_mark = lambda t: getattr(jp, "_test_mark", 5.0)
jp.opt_mark = lambda t: getattr(jp, "_test_mark", 5.0)
jp.tape_truth_pnl = lambda t, f: None
jp.commission_of = lambda t: 0.0
jp._check_exit_diverge = lambda *a, **k: None
jp._warn_entry_fill = lambda *a, **k: None
jp._place_tpo = lambda t, st: None     # default off; enabled per test


class _FE:
    venue = "alpaca"

    def __init__(self):
        self.orders = []
        self.cancelled = []
        self._fill = ("new", None)
        self.close_ok = True
        self.close_reason = ""
        self.cancel_ok = True

    def close(self, t, limit_price=None, qty=None, tif="day"):
        self.orders.append((limit_price, qty, tif))

        class R:
            ok, order_id, reason = True, "close-1", "s"
        if not self.close_ok:

            class R2:
                ok, order_id = False, None
                reason = self.close_reason or "refused"
            return R2()
        return R()

    def cancel(self, oid):
        self.cancelled.append(oid)
        return self.cancel_ok, "" if self.cancel_ok else "cancel refused"

    def order_fill(self, oid):
        return getattr(self, "_fill", ("new", None))

    def order_quantity(self, o):
        return 1

    def leg_fills(self, oid):
        return getattr(self, "_leg_fills", None)


fe = _FE()
jp._TRADIER = lambda: fe
jp._venue_exec = lambda t: fe
# the venue-aware status reader must hit the FIXTURE, never the live broker
jp._close_status = lambda t: fe.order_fill((t or {}).get("close_order_id"))


def _trade(**kw):
    t = {"id": "TL1", "status": "open_tradier", "executor": "tradier",
         "instrument": "SPXW", "symbol": "SPXW", "venue": "alpaca",
         "direction": "short", "entry": 8.0, "qty": 1,
         "legs": [[7200.0, "call", "sell"], [7220.0, "call", "buy"]],
         "expiry": "2026-12-18"}
    t.update(kw)
    return t


# ============================================ (1) composite-id fan-out
ex = alpaca_exec.AlpacaOptionsExecutor()
calls = []
_canned = {
    "a-1": {"id": "a-1", "status": "filled", "side": "sell",
            "filled_avg_price": "14.4", "filled_qty": "1", "qty": "1",
            "symbol": "SPXW261210P07075000"},
    "a-2": {"id": "a-2", "status": "filled", "side": "buy",
            "filled_avg_price": "1.35", "filled_qty": "1", "qty": "1",
            "symbol": "SPXW261210C07085000"},
    "a-3": {"id": "a-3", "status": "expired", "side": "sell",
            "filled_avg_price": None, "filled_qty": "0", "qty": "1",
            "symbol": "SPXW261210C07075000"},
}


def _fake_call(method, path, body=None, data_host=False):
    calls.append((method, path))
    oid = path.rsplit("/", 1)[-1]
    if method == "GET":
        d = _canned.get(oid)
        return {"ok": bool(d), "status": 200 if d else 404,
                "data": d or {}, "reason": "" if d else "not found"}
    return {"ok": True, "status": 200, "data": {"id": oid}}


ex._call = _fake_call
ok, why = ex.cancel("a-1,a-2")
check("cancel fans out per composite id",
      ok and sum(1 for m, p in calls if m == "DELETE") == 2, str(calls))
st_f, px_f = ex.order_fill("a-1,a-2")
check("package order_fill: all filled -> ('filled', net credit)",
      st_f == "filled" and abs(px_f - (14.4 - 1.35)) < 1e-6, f"{st_f} {px_f}")
st_p, px_p = ex.order_fill("a-1,a-3")
check("package order_fill: partial -> 'partially_filled' (never 'filled')",
      st_p == "partially_filled", f"{st_p} {px_p}")
q = ex.order_quantity("a-1,a-2")
check("package order_quantity = min over legs", q == 1.0, str(q))

# ============================================ (3) TPO fill books the exit
fe._fill = ("filled", 6.4)
t = _trade(id="TLT", entry=8.0, _tpo=True, tpo_id="tpo-1", tpo_px=6.4)
st = {"open": {"TLT": t}, "closed": {}}
_REAL_PLACE_TPO(t, st)
check("a FILLED TPO books the exit (the +20% banks)",
      t.get("status") == "closed" and abs((t.get("pnl") or 0) - 160.0) < 1e-6,
      f"status={t.get('status')} pnl={t.get('pnl')}")
check("the TPO fill cancels nothing stale and clears the guard",
      t.get("_tpo") is False and not t.get("tpo_id"),
      f"_tpo={t.get('_tpo')} tpo_id={t.get('tpo_id')}")

# ============================================ (4) exit booking cancels TPO
fe.orders.clear()
fe.cancelled.clear()
fe.close_ok = True
t2 = _trade(id="TLE", entry=8.0, tpo_id="tpo-2", _tpo=True)
st2 = {"open": {"TLE": t2}, "closed": {}}
jp.book_tradier_close(t2, 7.0, st2)
check("any exit booking cancels the resting TPO",
      "tpo-2" in fe.cancelled and not t2.get("tpo_id"),
      str(fe.cancelled))

# ============================================ (5) exact status gates
check("'partially_filled' is not 'filled'", not jp._st_is_filled("partially_filled"))
check("'filled' is 'filled' (any case/pad)",
      jp._st_is_filled(" FILLED ") and jp._st_is_filled("filled"))
check("_st_is_partial recognises the partial token",
      jp._st_is_partial("partially_filled") and not jp._st_is_partial("filled"))

# a partial close status must NOT book (fresh lim_at: no zombie path)
t2b = _trade(id="TLX", status="close_pending", close_order_id="c-1", entry=8.0,
             lim_at=time.time())
fe._fill = ("partially_filled", 5.0)
st2b = {"open": {"TLX": t2b}, "closed": {}}
jp.check_tradier_close(t2b, st2b)
check("a partial close status books nothing",
      t2b.get("status") == "close_pending" and t2b.get("pnl") is None,
      f"status={t2b.get('status')}")

# ============================================ (6) past-DTE gate ANY clock
fe.orders.clear()
jp.market_open_now = lambda: True          # IN session — the storm window
t3 = _trade(id="TLP", expiry="2026-12-08", entry=1.35,
            legs=[[7075.0, "call", "sell"], [7085.0, "call", "buy"]])
st3 = {"open": {"TLP": t3}, "closed": {}}
jp.close_trade(t3, 1.2, "stop hit", st3)
check("a PAST-DTE contract routes to settle during market hours",
      t3.get("_close_dead") is True and not fe.orders,
      f"dead={t3.get('_close_dead')} orders={fe.orders}")
jp.market_open_now = lambda: False

# ============================================ (7) cancel-fail: id kept
fe._fill = ("new", None)
fe.cancel_ok = False
t4 = _trade(id="TLZ", status="close_pending", close_order_id="c-9",
            lim_at=time.time() - 2000, entry=8.0)
st4 = {"open": {"TLZ": t4}, "closed": {}}
jp.check_tradier_close(t4, st4)
check("a failed zombie cancel keeps the order id (D173/D295)",
      t4.get("close_order_id") == "c-9", str(t4.get("close_order_id")))
fe.cancel_ok = True
t4["lim_at"] = time.time() - 2000
jp.check_tradier_close(t4, st4)
check("a confirmed zombie cancel pops the id and reopens",
      not t4.get("close_order_id") and t4.get("status") == "open_tradier",
      f"oid={t4.get('close_order_id')} status={t4.get('status')}")

# ============================================ (8) debit settle sign
jp._positions_now = lambda: {}
jp._expiry_close = lambda sym, day: 8000.0     # far above the strikes
jp._place_tpo = lambda t, st: None
t5 = _trade(id="TLD", entry=3.0, qty=1, expiry="2026-12-10",
            legs=[[7240.0, "put", "buy"], [7215.0, "put", "sell"]])
st5 = {"open": {"TLD": t5}, "closed": {}}
jp._session_closed_now = lambda: True
jp.settle_expired(st5)
exp_debit = jp._spread_expiry_pnl(t5["legs"], -3.0, 1, 8000.0)
check("a debit structure settles with the SIGNED entry (D310)",
      t5.get("status") == "closed" and t5.get("pnl") == exp_debit
      and (t5.get("pnl") or 0) <= 0,
      f"pnl={t5.get('pnl')} expected={exp_debit}")
jp._session_closed_now = lambda: False

# ============================================ (9) trim books as a trim
fe.orders.clear()
fe._fill = ("filled", 2.0)
t6 = _trade(id="TLR", entry=1.0, direction="long", qty=5, close_qty=2,
            legs=[[100.0, "call", "buy"], [105.0, "call", "sell"]],
            expiry="2026-12-18")
st6 = {"open": {"TLR": t6}, "closed": {}}
jp.market_open_now = lambda: True
jp.close_trade(t6, 2.0, "trim 2", st6)
check("close_qty survives placement (the trim size rides the row)",
      t6.get("close_qty") == 2 and fe.orders and fe.orders[0][1] == 2,
      f"close_qty={t6.get('close_qty')} orders={fe.orders}")
jp.book_tradier_close(t6, 2.0, st6)
check("a 2-of-5 trim books 2 closed / 3 remain (D292)",
      t6.get("qty") == 3 and t6.get("status") == "open_tradier"
      and "trimmed" in str(t6.get("fill_note")),
      f"qty={t6.get('qty')} status={t6.get('status')} note={t6.get('fill_note')}")

# ============================================ (10) trade_id join
import csv as _csv  # noqa: E402
_ld = pathlib.Path(__file__).parent / "signals.test.csv"
jp.ledger_row = _REAL_LEDGER_ROW
jp.ledger_row({"id": "TLL", "event": "TEST-D296", "msg_id": "m1",
               "instrument": "SPXW", "status": "x", "reason": "battery"})
_rows = list(_csv.reader(_ld.open(encoding="utf-8"))) if _ld.exists() else []
_hdr = _rows[0] if _rows else []
_last = _rows[-1] if _rows else []
_tid = _last[_hdr.index("trade_id")] if _hdr and "trade_id" in _hdr and _last else ""
check("signals.csv rows carry the trade_id join (D296)", _tid == "TLL",
      f"trade_id={_tid!r}")
jp.ledger_row = lambda r: None

# ============================================ (11) D294 fill-time gate
fe.orders.clear()
fe._fill = ("filled", 1.35)                 # net 1.35 vs called 8.00
t7 = _trade(id="TLG", entry=8.0, status="pending_entry",
            order_id="g-1,g-2", msg_id="m2")
st7 = {"open": {"TLG": t7}, "closed": {}}
jp.market_open_now = lambda: True
_rec = getattr(jp, "_reconcile_resting_fills", None)
if _rec:
    _rec(st7)
    check("the fill-time gate flattens a dead vehicle (D294)",
          "D294" in str(t7.get("fill_note") or "") and bool(fe.orders),
          f"note={t7.get('fill_note')} orders={fe.orders}")
else:
    check("the fill-time gate flattens a dead vehicle (D294)", False,
          "_reconcile_resting_fills not found")

# ============================================ (12) reader nets the package
fe.orders.clear()
fe._fill = ("filled", 5.05)                 # the real net credit
t8 = _trade(id="TLN", entry=8.0, status="pending_entry",
            order_id="n-1,n-2,n-3,n-4", msg_id="m3",
            legs=[[7075.0, "put", "sell"], [7085.0, "call", "buy"],
                  [7065.0, "put", "buy"]])
st8 = {"open": {"TLN": t8}, "closed": {}}
if _rec:
    _rec(st8)
    check("the reader books the NET of the leg fills (D290)",
          t8.get("status") == "open_tradier"
          and "5.05 net" in str(t8.get("fill_note") or ""),
          f"status={t8.get('status')} note={t8.get('fill_note')}")
else:
    check("the reader books the NET of the leg fills (D290)", False,
          "_reconcile_resting_fills not found")

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
