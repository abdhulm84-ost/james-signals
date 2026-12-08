"""test_d258_wrong_parks.py — his ticker casing and his date typos never
park a real trade again (2026-12-07, msgs 4963/4964).

4964 f"RuT sell 2775p n buy 2765p n collect $500 for {_MON_T}" — the all-caps
ticker probe missed his "RuT", the 4-digit re-anchor rebuilt the RUT
trade as SPXW, and the spot guard parked a VALID trade as a 'bad print'
(SPXW 7282.8 vs RUT strikes 2775). 4963 "Sell SPX 7290p n buy 7275p n
collect $620 to $630 for 12/6" — 12/6 is a SUNDAY (no session exists);
the date fell into the D238 today-but-shut door and parked it.

Both = the "missed on his typos" class. The fixes: known roots count
case-insensitively (and 4-digit splits RUTW <3500 vs SPXW), and a
non-session expiry snaps (the D255 order: the ticket date first, the
next session second) before any park door.

Run: python test_d258_wrong_parks.py   (exit 0 = green)
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp             # noqa: E402

FAILS = []
def check(name, got, want):
    ok = got == want
    print(f"{'PASS' if ok else 'FAIL'}  {name}  = {got!r}"
          + ("" if ok else f"  want {want!r}"))
    if not ok:
        FAILS.append(name)


import datetime as _dt
def _next_wd(target_wd):
    d = _dt.date.today()
    while d.weekday() != target_wd or d <= _dt.date.today():
        d += _dt.timedelta(days=1)
    return d.isoformat()
_MON = _next_wd(0)      # the next Monday (the valid session)
_SAT = _next_wd(5)      # the next Saturday (the non-session typo date)
_TUE = _next_wd(2)      # the image-date winner
def _md(iso):
    return iso[5:7].lstrip("0") + "/" + iso[8:10].lstrip("0")
_SAT_T = _md(_SAT)     # the text form ("12/12")
_MON_T = _md(_MON)

RECORDED = {"quotes": [], "parks": [], "rows": [], "pushes": []}

class _FakeT:
    def __init__(self):
        self.placed = []
    def place(self, rec):
        self.placed.append(rec)
        class _Ex:
            order_id = "80001"
            ok = True
            reason = "queued (test)"
        return _Ex()
    def cancel(self, oid):
        return (True, None)

FAKE = _FakeT()
jp.log = lambda m: None
jp.save_state = lambda *a, **k: None
jp.push = lambda *a, **k: RECORDED["pushes"].append(a)
jp.park_signal = lambda *a, **k: RECORDED["parks"].append(a)
jp.ledger_row = lambda r, **k: RECORDED["rows"].append(r)
jp.market_open_now = lambda: False
jp._session_closed_now = lambda: False   # pre-open: not closed, not yet open
jp._TRADIER = lambda: FAKE
def _q(u, *a, **k):
    RECORDED["quotes"].append(str(u))
    return 2772.0
jp._under_quote = _q
jp.opt_quote = lambda *a, **k: 4.95

def _st():
    return {"open": {}, "closed": {}}

RUT_NORM = {"instrument": "RUT", "confidence": 80, "horizon": "intraday",
            "entry": 5.0, "targets": [], "stop": None,
            "spread": {"legs": [
                {"strike": 2775, "right": "p", "action": "sell", "qty": 1},
                {"strike": 2765, "right": "p", "action": "buy", "qty": 1}]}}

print("D258 — msg 4964: his 'RuT' casing keeps the RUT book (no re-anchor)")
RECORDED["quotes"].clear(); RECORDED["parks"].clear()
jp.open_multileg_tradier(dict(RUT_NORM),
                         f"RuT sell 2775p n buy 2765p n collect $500 for {_MON_T}",
                         "4964T", _st())
check("the spot guard quoted the RUT book (not SPXW)",
      any("RUT" in q or "US2000" in q or "IWM" in q for q in RECORDED["quotes"]),
      True)
check("the trade was not parked", RECORDED["parks"], [])

print("D258 — msg 4963: the Sunday date snaps to the next session")
RECORDED["parks"].clear(); RECORDED["rows"].clear(); FAKE.placed.clear()
SPX_NORM = {"instrument": "SPX500", "confidence": 80, "horizon": "intraday",
            "entry": 6.2, "targets": [], "stop": None,
            "spread": {"legs": [
                {"strike": 7290, "right": "p", "action": "sell", "qty": 1},
                {"strike": 7275, "right": "p", "action": "buy", "qty": 1}]}}
jp._under_quote = lambda u, *a, **k: (RECORDED["quotes"].append(str(u)),
                                      7282.8)[1]
jp.open_multileg_tradier(dict(SPX_NORM),
                         f"Sell SPX 7290p n buy 7275p n collect $620 to $630 "
                         f"for {_SAT_T}", "4963T", _st())
_snap = [r for r in RECORDED["rows"]
         if "date typo corrected" in str(r.get("reason") or "")]
check("the snap was announced in the ledger", len(_snap) >= 1, True)
if _snap:
    check("the weekend date snapped to the next session",
          (_SAT in _snap[0]["reason"] and _MON in _snap[0]["reason"]),
          True)
check("the date door no longer parks it (any park is now policy, not a "
      "date reason)",
      all("is today" not in str(a[3] if len(a) > 3 else "")
          and "already past" not in str(a[3] if len(a) > 3 else "")
          for a in RECORDED["parks"]), True)

print("D258 — the no-ticker protection stays (msg 3579 class)")
RECORDED["quotes"].clear(); RECORDED["parks"].clear()
jp.open_multileg_tradier(dict(RUT_NORM),
                         "sell 2775p n buy 2765p n collect $500 for 12/7",
                         "3579T", _st())
check("a ticker-less 4-digit text still re-anchors (RUTW band)",
      any(("RUT" in q or "US2000" in q or "IWM" in q) for q in RECORDED["quotes"])
      or RECORDED["parks"] != [], True)

print("D258 — the image date wins the snap when present")
RECORDED["rows"].clear(); RECORDED["parks"].clear()
_n2 = dict(SPX_NORM)
_n2["img_expiry"] = _TUE                   # the ticket says Tuesday
jp.open_multileg_tradier(_n2,
                         f"Sell SPX 7290p n buy 7275p n collect $620 to $630 "
                         f"for {_SAT_T}", "4963T2", _st())
_s2 = [r for r in RECORDED["rows"]
       if "date typo corrected" in str(r.get("reason") or "")]
check("the ticket date won", (len(_s2) >= 1 and _TUE in _s2[0]["reason"]),
      True)

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
