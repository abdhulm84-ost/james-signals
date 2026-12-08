"""test_d264_exit_reconcile.py — an exit command sees the real book
(2026-12-09, the TL4991 chain: his "book gains on 7220/7235" arrived
twice — the text and the ticket — and both found "nothing open" while
the fill was real but invisible; the spread rode to the max loss).

Run: python test_d264_exit_reconcile.py   (exit 0 = green)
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
jp.save_state = lambda *a, **k: None
jp.push = lambda *a, **k: None
jp.ledger_row = lambda *a, **k: None

print("D264 — the invisible fill books at the reconcile")
jp._tradier_close_status = lambda oid: ("filled", 6.10)
st = {"open": {"TL4991": {"id": "TL4991", "status": "pending_entry",
                          "order_id": "abc-123", "entry": 6.1,
                          "instrument": "SPXW", "direction": "short",
                          "qty": 1, "legs": [[7220, "c", "sell"],
                                             [7235, "c", "buy"]]}},
      "closed": {}}
jp._reconcile_resting_fills(st)
t = st["open"]["TL4991"]
check("the row is now open", t["status"], "open_tradier")
check("the fill booked", t.get("tape_entry") or t.get("entry"), 6.10)
check("the note names D264", ("D264" in (t.get("fill_note") or "")), True)

print("D264 — a resting order (no fill) stays untouched")
jp._tradier_close_status = lambda oid: ("open", None)
st2 = {"open": {"T2": {"id": "T2", "status": "pending_entry",
                       "order_id": "xyz", "entry": 5.0}},
       "closed": {}}
jp._reconcile_resting_fills(st2)
check("still pending", st2["open"]["T2"]["status"], "pending_entry")

print("D264 — the exit door runs the reconcile first")
RAN = []
jp._reconcile_resting_fills = lambda st: RAN.append(True)
jp.handle_exit_update("book gains", {"instrument": "SPXW"}, "T3",
                      {"open": {}, "closed": {}}, "book gains on 7220/7235")
check("the reconcile ran at the exit door", RAN, [True])

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
