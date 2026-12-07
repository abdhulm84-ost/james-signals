"""test_d257_market_judge.py — the pipe decides the resting entry
(2026-12-07, the user: "this is the decision that the pipe should make
rather me suggesting something... bottom line we cant lose the trade and
we are losing then skip or you make correction as per the market
movement then enter with appropriate entry/fill values").

The CHPT shape is the proof case: his $1.00 call, his $0.50 stop, the
mark at $0.125 with CHPT at $9.40 vs the $12 strike — the thesis died by
HIS OWN STOP before the open. The judge says SKIP; the user is not asked.

Run: python test_d257_market_judge.py   (exit 0 = green)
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

jp.log = lambda m: None
jp.push = lambda *a, **k: None
jp.save_state = lambda *a, **k: None
jp.ledger_row = lambda *a, **k: None

CHPT = {"id": "O1796423312", "msg_id": "4930R2", "symbol": "CHPT",
        "opt_id": "CHPT 261218C00012000", "opt_underlying": "CHPT",
        "opt_expiry": "2026-12-18", "expiry": "2026-12-18",
        "direction": "long", "entry": 1.0, "stop": 0.5,
        "targets": [1.2, 1.5, 2.0], "qty": 1, "order_id": "40241",
        "status": "pending", "executor": "tradier"}

print("D257 — the CHPT proof case (his stop breached before the open)")
jp.opt_quote = lambda *a, **k: 0.125
jp._under_quote = lambda *a, **k: 9.40
jp.market_open_now = lambda: False
v, n, px = jp._market_judge(dict(CHPT), {})
check("the verdict is SKIP", v, "SKIP")
check("the reason names his stop", ("his stop 0.5 breached" in n), True)
check("no correction offered", px, None)

print("D257 — the alive-cheaper shape needs no correction (the limit ceiling)")
jp.opt_quote = lambda *a, **k: 0.85
v, n, px = jp._market_judge(dict(CHPT), {})
check("a cheaper market RESTS the order", v, "REST")
check("the limit captures the better price", px, None)

print("D257 — the bounded correction (the thesis alive, the market moved up)")
jp.opt_quote = lambda *a, **k: 1.08
jp.market_open_now = lambda: True
v, n, px = jp._market_judge(dict(CHPT), {})
check("the verdict is CORRECTED", v, "CORRECTED")
check("the corrected entry is the market", px, 1.08)

print("D257 — the gap class (the market is past his number)")
jp.opt_quote = lambda *a, **k: 2.5
v, n, px = jp._market_judge(dict(CHPT), {})
check("the gap parks, never chases", v, "SKIP")
check("the reason names the gap class", ("gap class" in n), True)

print("D257 — the physics death (deep OTM + the mark collapsed)")
t2 = dict(CHPT); t2["stop"] = 0.2
jp.opt_quote = lambda *a, **k: 0.30
jp._under_quote = lambda *a, **k: 8.50
v, n, px = jp._market_judge(t2, {})
check("the physics say the thesis is dead", v, "SKIP")
check("the reason names the OTM state", ("OTM" in n), True)

print("D257 — the graceful rule (a missing check never decides)")
jp.opt_quote = lambda *a, **k: None
v, n, px = jp._market_judge(dict(CHPT), {})
check("no quote -> REST (never blocks)", v, "REST")
def _boom(*a, **k):
    raise OSError("network")
jp.opt_quote = _boom
check("a raising quote never decides",
      jp._market_judge(dict(CHPT), {})[0], "REST")
check("no entry -> REST",
      jp._market_judge({"opt_id": "X"}, {})[0], "REST")

print("D257 — the corrected re-place (cancel + place at the market)")
class _FakeT:
    def __init__(self):
        self.cancels, self.placed = [], []
    def cancel(self, oid):
        self.cancels.append(oid)
        return (True, None)
    def place(self, rec):
        self.placed.append(rec)
        class _Ex:
            order_id = "90001"
        return _Ex()
FAKE = _FakeT()
jp._TRADIER = lambda: FAKE
t3 = dict(CHPT)
jp._d257_reprice(t3, 1.08, {})
check("the stale limit was cancelled", FAKE.cancels, ["40241"])
check("the new order placed", len(FAKE.placed), 1)
if FAKE.placed:
    _rec = FAKE.placed[0]
    check("the corrected credit is the buffered market",
          getattr(_rec, "credit", None), 1.24)
check("the row's entry is corrected", t3.get("entry"), 1.08)
check("the new order id is recorded", t3.get("order_id"), "90001")
check("the note names D257", ("D257" in (t3.get("fill_note") or "")), True)

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
