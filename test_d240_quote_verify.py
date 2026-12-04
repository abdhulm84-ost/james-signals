"""test_d240 — the entry quote-verify + the intent/gerund claims (2026-12-04).

The 4917 miss: the call rested at his 4.40 with the quote reading '28%
unfavourable drift, thin at market' — while the screenshot he posted the
same minute showed the real spread at $4.50. The fix (the D235 doctrine on
the entry side):
  A. the drift speaks only when the quote VERIFIES it — a thin first read
     is re-quoted fresh (cache-busted) before it can tier or refuse;
  B. a verified cross at our limit fills AT THE LIMIT — twice in a row
     (the D222 persist), one reading never fills;
  C. the venue-free fill closes as a simulated close (the shorts lane).
Plus D241 ('we can book gains' = intent claim, never a phantom exit) and
D242 ('Booking gains' gerund captures as a claim).

Run: python test_d240_quote_verify.py   (exit 0 = green)
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import entry_confidence as ec       # noqa: E402
import intent_layer as il           # noqa: E402
import james_pipe as jp             # noqa: E402

FAILS = []
def check(name, got, want):
    ok = got == want
    print(f"{'PASS' if ok else 'FAIL'}  {name}  = {got!r}"
          + ("" if ok else f"  want {want!r}"))
    if not ok:
        FAILS.append(name)

LEGS = [{"strike": 7380, "right": "c", "action": "sell"},
        {"strike": 7390, "right": "c", "action": "buy"}]

# ---- A. the drift verify (entry_confidence) -----------------------------
ec._budget_take = lambda: False          # never touch the flow source here

def run_check(mid, reread):
    jp.spread_credit_mid = lambda u, e, l: reread
    res = ec.check_entry({"his_credit": 4.40}, "", under="SPXW", legs=LEGS,
                         tcredit=4.40, expiry="2026-12-04", mid=mid)
    return res.get("reasons") or []

print("D240-A — the drift speaks only when the quote verifies it")
r = run_check(3.20, 4.50)          # phantom drift vs the real 4.50 market
check("phantom drift: unverified note", any("unverified" in x for x in r), True)
check("phantom drift: 'late:' never fires", any(x.startswith("late:") for x in r), False)
r = run_check(3.05, 3.08)          # verified gap (30.7% on his 4.40)
check("verified gap: 'late:' fires", any(x.startswith("late:") for x in r), True)
r = run_check(3.20, None)          # re-read fails entirely
check("re-read dead: unverified note", any("unverified" in x for x in r), True)
check("re-read dead: 'late:' never fires", any(x.startswith("late:") for x in r), False)

# ---- B. the verified-cross fill (the D222 persist + the limit bound) ----
print("D240-B — a verified cross at the limit fills at the limit, twice")
def mk_trade():
    return {"id": "TLT", "entry": 4.40, "his_credit": 4.40,
            "instrument": "SPXW", "expiry": "2026-12-04",
            "legs": [(7380, "c", "sell"), (7390, "c", "buy")]}

jp.opt_quote = lambda occ, ttl=0: 8.00 if "7380" in occ else 3.50   # net 4.50
t = mk_trade()
check("cycle 1 (fillable): waits for persistence", jp._verified_entry_fill(t), (False, None))
check("cycle 1 stashes the read", t.get("_entry_quote_prev"), 4.50)
check("cycle 2 (fillable): fills AT the limit", jp._verified_entry_fill(t), (True, 4.40))

jp.opt_quote = lambda occ, ttl=0: 7.20 if "7380" in occ else 4.00   # net 3.20
t = mk_trade()
check("cycle 1 (below limit): no fill", jp._verified_entry_fill(t), (False, None))
check("cycle 2 (below limit): no fill", jp._verified_entry_fill(t), (False, None))

jp.opt_quote = lambda occ, ttl=0: 8.00 if "7380" in occ else 3.50
t = mk_trade()
jp._verified_entry_fill(t)                      # first cross 4.50
jp.opt_quote = lambda occ, ttl=0: 7.20 if "7380" in occ else 4.00   # wobble
check("cross-wobble: persist refuses", jp._verified_entry_fill(t), (False, None))

jp.opt_quote = lambda occ, ttl=0: 2.10          # single-lane debit quote
t1 = {"id": "TLS", "entry": 2.30, "opt_id": "SPXW261204C07380000", "legs": []}
check("single debit: cycle 1 waits", jp._verified_entry_fill(t1), (False, None))
check("single debit: 2.10 <= 2.30 fills", jp._verified_entry_fill(t1), (True, 2.30))

# ---- C. the intent + gerund claims (D241/D242) -------------------------
print("D241/D242 — the intent and gerund claims")
check("can book gains: claim records",
      any(x.startswith("intent:") for x in il.claims_in(
          "It will stay below 7415 but we can book gains to avoid auto closure")), True)
check("can book gains: never an exit",
      jp.exit_command_wins("It will stay below 7415 but we can book gains "
                           "to avoid auto closure"), False)
check("Booking gains gerund: claim records",
      il.claims_in("Booking gains"), ["qualitative: Booking gains"])
check("Taking gains gerund: claim records",
      any("Taking" in x for x in il.claims_in("Taking gains on the calls")), True)
check("all can book gains now: the D227 class still exits",
      jp.exit_command_wins("all can book gains now"), True)

# ---- regressions (the exit/claim neighbourhood) ------------------------
print("regressions")
check("hedge exit still fires",
      jp.exit_command_wins("Pl book gains if still holding Bear calls"), True)
check("named exit still fires",
      jp.exit_command_wins("Take gains on bear calls"), True)
check("recap still out",
      jp.exit_command_wins("If anyone missed booking gains, still it is "
                           "in gains"), False)
check("35% claim intact", il.claims_in("Take gains, 35% again"), ["+35%"])
check("40% claim intact", il.claims_in("40%"), ["+40%"])
check("20K+ claim intact", il.claims_in("20K+"), ["+$20K"])
check("entry credit is not a claim",
      il.claims_in("collect $880 for today"), [])

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
