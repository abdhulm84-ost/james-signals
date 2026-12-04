"""test_d254_advisory_referee.py — the flow referee advises, never gates
(2026-12-05, the user's sequencing: "first week take the straight trades
and improve our wins then build this as advisory first then promote").

The m4936 class: the gate read 32% below his number and parked; his
ticket proved he filled 5.25. The referee reads what the tape actually
printed at the short strike and records the verdict BESIDE the decision.
v1 = advisory only (the reason column); the promotion is the user's word.

Run: python test_d254_advisory_referee.py   (exit 0 = green)
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import entry_confidence as ec       # noqa: E402
import flow_feed as ff              # noqa: E402

FAILS = []
def check(name, got, want):
    ok = got == want
    print(f"{'PASS' if ok else 'FAIL'}  {name}  = {got!r}"
          + ("" if ok else f"  want {want!r}"))
    if not ok:
        FAILS.append(name)

REAL_REF = ff.strike_referee
ec._budget_take = lambda: True
ff.flow_side = lambda u, m=10: ("", {}, None)
ff._CACHE.clear()

LEGS = [{"strike": 7305, "right": "p", "action": "sell"},
        {"strike": 7290, "right": "p", "action": "buy"}]

print("D254 — the referee note rides beside the decision")
ff.strike_referee = lambda *a, **k: (5.25, 3)
res = ec.check_entry({"his_credit": 5.25}, "", under="SPY", legs=LEGS,
                     tcredit=5.25, expiry="2026-12-04", mid=3.85)
rs = res.get("reasons") or []
check("the note appears (the tape printed 5.25)",
      any("flow-referee" in str(r) and "5.25" in str(r) for r in rs), True)
check("the gate verdict is unchanged by the referee (advisory)",
      any(str(r).startswith("late:") or "drift" in str(r) or "unverified" in str(r)
          for r in rs), True)

print("D254 — no prints: no note, no effect")
ff.strike_referee = lambda *a, **k: None
res = ec.check_entry({"his_credit": 5.25}, "", under="SPY", legs=LEGS,
                     tcredit=5.25, expiry="2026-12-04", mid=3.85)
rs = res.get("reasons") or []
check("the absent tape leaves no note",
      any("flow-referee" in str(r) for r in rs), False)
check("the read still completes", isinstance(rs, list), True)

print("D254 — the referee math (the weighted theo average)")
ff._CACHE.clear()
ff.flow_side = lambda u, m=10: ("", {}, None)
ff.strike_referee = REAL_REF
ff.flow_recent = lambda *a, **k: [
    {"strike": 7305, "option_type": "put", "theo": "5.20",
     "premium": "78000", "executed_at": "2099-01-01T00:00:00Z"},
    {"strike": 7305, "option_type": "put", "theo": "5.30",
     "premium": "79500", "executed_at": "2099-01-01T00:00:00Z"}]
r = ff.strike_referee("SPY", 7305, "put", minutes=60 * 24 * 365)
check("the two prints average", r[0] if r else None, 5.25)
check("the print count", r[1] if r else None, 2)

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
