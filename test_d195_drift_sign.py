"""test_d195_drift_sign.py — the entry drift gate is SIGNED (D195).

Incident (2026-11-30, msg 4784 -> GS 830C): we filled 15.0 against his
13.7 ask (+9.5% UNFAVOURABLE on a debit) and the drift gate said nothing —
single options skipped the check entirely (legs==[] -> no mid -> no check),
and the metric itself was abs() so it flagged favourable fills ('33% off'
on TL4786's +19% credit) while missing real unfavourable ones. Rule: only
the unfavourable side warns — paying MORE (debit) / collecting LESS (credit)
— and single options drift too.

Run: python test_d195_drift_sign.py   (exit 0 = green)
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import entry_confidence as ec      # noqa: E402
import james_pipe as jp             # noqa: E402

FAILS = []


def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)


CREDIT = [{"action": "sell", "strike": 7335.0, "right": "call"},
          {"action": "buy", "strike": 7350.0, "right": "call"}]
DEBIT = [{"action": "buy", "strike": 7345.0, "right": "put"},
         {"action": "sell", "strike": 7335.0, "right": "put"}]
SINGLE = {"option": {"strike": 830.0, "right": "call"}, "entry": 13.7}


def reasons_of(**kw):
    kw.setdefault("text", "")
    kw.setdefault("mid", None)
    return ec.check_entry(kw.pop("norm") or {}, **kw).get("reasons") or []


def has_drift(rs):
    return any("unfavourable" in r or "late" in r or "entry gap" in r
               or "drift" in r for r in rs)


# ---- 1. the GS class: a single option debit drifts UP = unfavourable ------
jp.spread_credit_mid = lambda *a, **k: 15.0
rs = reasons_of(norm=SINGLE, under="GS", legs=[], tcredit=13.7,
                expiry="2026-12-04")
check("D195: the single-option debit IS checked (GS 15.0 vs his 13.7)",
      has_drift(rs), str(rs))
check("D195: the flag names the unfavourable direction",
      any("unfavourable" in r or "gap" in r for r in rs), str(rs))

# paying LESS than his ask is favourable — silent
jp.spread_credit_mid = lambda *a, **k: 12.0
rs = reasons_of(norm=SINGLE, under="GS", legs=[], tcredit=13.7,
                expiry="2026-12-04")
check("D195: a favourable debit fill (paying less) stays silent",
      not has_drift(rs), str(rs))

# ---- 2. the credit side ---------------------------------------------------
# collecting MORE than his ask is favourable (the TL4786 class) — silent
rs = reasons_of(norm={}, under="SPXW", legs=CREDIT, tcredit=6.3,
                expiry=None, mid=8.4)
check("D195: a favourable credit fill (collecting more) stays silent",
      not has_drift(rs), str(rs))

# collecting LESS is unfavourable (the TL4795 class) — flagged late.
# D240 re-reads the quote to verify the gap: re-stub 6.2 (scenario 2's 12.0
# would fail verification and read "unverified" instead of "late")
jp.spread_credit_mid = lambda *a, **k: 6.2
rs = reasons_of(norm={}, under="SPXW", legs=CREDIT, tcredit=9.4,
                expiry=None, mid=6.2)
check("D195: the thin credit fill (6.2 vs his 9.4) flags late",
      any("late" in r and "unfavourable" in r for r in rs), str(rs))

# ---- 3. the debit spread side --------------------------------------------
rs = reasons_of(norm={}, under="SPXW", legs=DEBIT, tcredit=4.0,
                expiry=None, mid=5.2)
check("D195: a debit spread paying more flags unfavourable",
      has_drift(rs), str(rs))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
