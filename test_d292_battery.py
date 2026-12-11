"""test_d292_battery.py — the P1 battery (2026-12-11 full-stack scan).

Pins: the direction-aware market judge (shorts stop getting skip-murdered),
the short-side reprice, the close_option pending_close dedupe (the x523
exit-dedupe hole), the day-close report's day window + legs sign + at-cost
label, and the TIF reaching the venue (duration -> alpaca tif).

Run: python test_d292_battery.py   (exit 0 = green)
"""
import datetime
import json
import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import alpaca_exec  # noqa: E402
import day_close_report as dcr  # noqa: E402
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
jp.market_open_now = lambda: True
jp.us_today = lambda: datetime.date(2026, 12, 11)


class _FE:
    def __init__(self):
        self.placed = []
        self.cancelled = []

    def place(self, rec):
        self.placed.append(rec)

        class R:
            ok, order_id, reason = True, "p-1", "placed"
        return R()

    def cancel(self, oid):
        self.cancelled.append(oid)
        return True, ""


fe = _FE()
jp._TRADIER = lambda: fe
jp._venue_exec = lambda t: fe


class _NS:
    def __init__(self, **kw):
        self.__dict__.update(kw)


# ============================================ judge: short survives
jp.opt_quote = lambda *a, **k: 4.95        # within 2% of entry 5.0
t = {"id": "J1", "direction": "short", "entry": 5.0, "stop": 7.0,
     "opt_id": "SPXW261218C07075000", "opt_underlying": "SPXW"}
v, why, px = jp._market_judge(t, {})
check("a healthy RESTING SHORT holds (not skip-murdered)",
      v == "REST", f"{v} {why}")

jp.opt_quote = lambda *a, **k: 7.5         # above the short's stop 7.0
v, why, px = jp._market_judge(t, {})
check("a short's stop breach (mk ABOVE stop) skips", v == "SKIP", f"{v} {why}")

jp.opt_quote = lambda *a, **k: 4.0         # 20% below entry: gap class
v, why, px = jp._market_judge(t, {})
check("a short's runaway (mk far BELOW entry) parks", v == "SKIP", f"{v} {why}")

tl = {"id": "J2", "direction": "long", "entry": 5.0, "stop": 4.0,
      "opt_id": "SPXW261218C07075000", "opt_underlying": "SPXW"}
jp.opt_quote = lambda *a, **k: 5.05
v, why, px = jp._market_judge(tl, {})
check("the long side is unchanged (REST)", v == "REST", f"{v} {why}")

# ============================================ reprice stays on its side
fe.placed.clear()
ts = {"id": "J3", "direction": "short", "entry": 5.0,
      "opt_id": "SPXW261218C07075000", "opt_underlying": "SPXW",
      "opt_expiry": "2026-12-18", "expiry": "2026-12-18", "qty": 1,
      "order_id": "old-1"}
jp._d257_reprice(ts, 4.0, {})
rec = fe.placed[-1] if fe.placed else None
_leg = rec.legs[0] if rec else None
check("a short reprice places a SELL leg at 0.85x (never a long buy)",
      rec is not None and _leg.action == "sell"
      and abs(rec.credit - 3.4) < 1e-6 and rec.direction == "short",
      f"action={getattr(_leg, 'action', None)} credit={getattr(rec, 'credit', None)} "
      f"dir={getattr(rec, 'direction', None)}")

# ============================================ close_option dedupe
jp.tiger = lambda: (None, object(), None)
tc = {"id": "J4", "status": "pending_close", "qty": 1, "entry": 3.0,
      "instrument": "SPXW", "symbol": "SPXW"}
st = {"open": {"J4": tc}, "closed": {}}
jp.close_option(tc, 5.0, 1, "second exit", st)
check("a second exit on a pending_close row is a no-op (D294)",
      tc.get("status") == "pending_close" and tc.get("pnl") is None
      and "J4" in st["open"],
      f"status={tc.get('status')} pnl={tc.get('pnl')}")

# ============================================ report: window + sign + label
tmp = pathlib.Path(tempfile.mkdtemp())
now_s = datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
(tmp / "state.json").write_text(json.dumps({
    "closed": {
        "R1": {"instrument": "SPXW", "pnl": 10.0, "exit_ts": now_s,
               "fill_note": "fresh exit"},
        "R2": {"instrument": "SPXW", "pnl": -99.0,
               "exit_ts": "2026-11-30 12:00:00", "fill_note": "stale row"},
    },
    "open": {
        "D1": {"instrument": "SPXW", "direction": "long", "entry": 3.0,
               "_exit_mark": 4.0, "qty": 1, "expiry": "2026-12-18",
               "legs": [[7240.0, "put", "buy"], [7215.0, "put", "sell"]]},
        "D2": {"instrument": "SPXW", "direction": "short", "entry": 8.0,
               "qty": 1, "expiry": "2026-12-18",
               "legs": [[7200.0, "call", "sell"], [7220.0, "call", "buy"]]},
    },
}), encoding="utf-8")
dcr.HERE = tmp
dcr.subprocess = _NS(run=lambda *a, **k: _NS(stdout="", stderr=""))
dcr.main()
rep = (tmp / "day_close_report.md").read_text(encoding="utf-8")
check("the report window is runtime (stale rows stay out)",
      "fresh exit" in rep and "stale row" not in rep, rep[:400])
check("debit legs mark with the LONG sign (+100 not -100)",
      "+100.00" in rep and "-100.00" not in rep, rep)
check("marks-less rows carry the at-cost label",
      "at cost" in rep, rep)

# ============================================ TIF reaches the venue
ex = alpaca_exec.AlpacaOptionsExecutor()
body_seen = {}
def _cap(method, path, body=None, data_host=False):
    body_seen.update(body or {})
    return {"ok": True, "status": 200, "data": {"id": "m-1"}}
ex._call = _cap
legs = [_NS(strike=7075.0, right="call", action="sell", qty=1),
        _NS(strike=7085.0, right="call", action="buy", qty=1)]
rec = _NS(legs=legs, credit=5.0, qty=1, direction="short",
          duration="gtc", expiry="2026-12-18", underlying="SPXW",
          symbol="SPXW")
r = ex.place(rec)
check("the record's GTC reaches the venue (duration -> tif, mleg atomic)",
      r.ok and body_seen.get("time_in_force") == "gtc"
      and body_seen.get("order_class") == "mleg",
      f"ok={r.ok} tif={body_seen.get('time_in_force')} class={body_seen.get('order_class')}")

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
