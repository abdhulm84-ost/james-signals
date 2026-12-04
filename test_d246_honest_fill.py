"""test_d246_honest_fill.py — a gift fill can never inflate the P&L
(2026-12-05, the TL4949 autopsy).

TL4949 closed on a stop at decision mark 10.40 and the sandbox "filled" at
4.10 — 61% divergent, physically below the spot-implied floor (the D129
alarm fired: "quote feed and fill disagree"). The BOOKED P&L still took the
gift (+$270) while the tape judged the real decision mark (−$360). D246:
when the fill diverges >30% from the decision mark, book AT the decision
mark and keep the D129 flag naming the raw fill.

Run: python test_d246_honest_fill.py   (exit 0 = green)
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

PUSHED = []
jp.push = lambda t, s: PUSHED.append(t)
jp.ledger_row = lambda r: None
jp.save_state = lambda st: None
jp.log = lambda m: None
jp._lc_finish = lambda *a, **k: None
jp.tape_truth_pnl = lambda t, f: None
jp.commission_of = lambda t: 0.0

def mk(mark=None):
    t = {"id": "TLX", "instrument": "SPXW", "direction": "short",
         "executor": "tradier", "entry": 6.8, "qty": 1}
    if mark is not None:
        t["_exit_mark"] = mark
    return t

print("D246 — the gift fill books at the decision mark")
PUSHED.clear()
t = mk(10.40)
jp.book_tradier_close(t, 4.10, {})
check("the booked P&L judges the mark (the 4949 shape)", t.get("pnl"), -360.0)
check("the exit price is the decision mark", t.get("exit_price"), 10.40)
check("the D129 flag still fires on the raw fill",
      any("DIVERGED" in str(x) for x in PUSHED), True)

print("D246 — the clean fill books at the fill")
PUSHED.clear()
t = mk(10.40)
jp.book_tradier_close(t, 10.20, {})
check("a small divergence books the real fill", t.get("pnl"), -340.0)
check("no D129 flag on the clean fill",
      any("DIVERGED" in str(x) for x in PUSHED), False)

print("D246 — no mark: the fill stands")
t = mk(None)
jp.book_tradier_close(t, 4.10, {})
check("the no-mark path books the fill", t.get("pnl"), 270.0)

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
