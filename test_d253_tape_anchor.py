"""test_d253_tape_anchor.py — the sandbox fill is never the tape anchor
(2026-12-05, the TL4931 ticket: his real entry 6.70, the book recorded
7.40 — the venue model polluted the tape's entry side).

The D217 anchor rule completed: the tradier sandbox SIMULATES its fills,
so the card (his stated / the parse entry) anchors the tape; the real
venues (Alpaca/BB at the NBBO) keep the fill anchor — a better fill there
is a real edge.

Run: python test_d253_tape_anchor.py   (exit 0 = green)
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

t1 = {"entry": 6.7, "executor": "tradier", "direction": "short", "qty": 1}
jp.rebase_levels(t1, 7.4)
check("the sandbox fill never anchors (the card does)",
      t1.get("tape_entry"), 6.7)

t2 = {"entry": 6.7, "executor": "alpaca", "direction": "short", "qty": 1}
jp.rebase_levels(t2, 7.4)
check("the real venue fill anchors (a better fill is real)",
      t2.get("tape_entry"), 7.4)

t3 = {"entry": 6.7, "executor": "tradier", "direction": "short", "qty": 1,
      "card_entry_far": True}
jp.rebase_levels(t3, 3.5)
check("the far-card flag keeps the card anchor", t3.get("tape_entry"), 6.7)

t4 = {"entry": 6.7, "executor": "bb", "direction": "short", "qty": 1}
jp.rebase_levels(t4, 6.7)
check("a same-price fill anchors normally", t4.get("tape_entry"), 6.7)

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
