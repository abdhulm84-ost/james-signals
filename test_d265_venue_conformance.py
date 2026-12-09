"""test_d265_venue_conformance.py — a blind venue refuses to trade
(2026-12-09, the D262 lesson: the Alpaca failover was wired WRITE-only
from day one — no order_fill — and the (None, None) swallow hid the
missing method for a week of invisible fills and one -$890 invoice).

The guard: every venue executor must implement the FULL interface the
pipe calls; a missing method fails LOUDLY at construction — never a
silent fall-over, never a silent (None, None).

Run: python test_d265_venue_conformance.py   (exit 0 = green)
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

print("D265 — a conforming executor passes")
class _Good:
    def place(self): pass
    def place_stock(self): pass
    def close(self): pass
    def cancel(self): pass
    def order_fill(self): pass
    def order_quantity(self): pass
    def quote_stock(self): pass
check("the conforming executor returns", jp._venue_conformance(_Good()) is not None, True)

print("D265 — a missing method fails LOUDLY")
class _Blind:
    def place(self): pass
    def close(self): pass
    def cancel(self): pass
try:
    jp._venue_conformance(_Blind())
    check("the blind venue raises", False, True)
except RuntimeError as e:
    check("the blind venue raises", True, True)
    check("the message names the gap", ("order_fill" in str(e) and "D265" in str(e)), True)

print("D265 — the live adapters conform (the contract in force)")
import alpaca_exec
check("the alpaca adapter passes",
      jp._venue_conformance(alpaca_exec.AlpacaOptionsExecutor()) is not None, True)

print("D265 — the test double conforms (the contract is universal)")
jp._is_test_run = lambda: True
jp._TRADIER_INST = None
check("the double passes", jp._TRADIER() is not None, True)

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
