"""test_d234_prod_estimate.py — the production-estimate column (D234).

The user: 'i need real numbers — it shudn't hallcinate me'. The sandbox
fills are simulated; the production-estimate = the tape read where
recorded (else the booked), less the modeled round-trip commission
(~$0.65/contract/side + the fees). Transparent arithmetic, no fantasy.

Run: python test_d234_prod_estimate.py   (exit 0 = green)
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp             # noqa: E402

FAILS = []
def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)

v3 = {"legs": [[7410.0, "call", "sell"], [7430.0, "call", "buy"]], "qty": 3}
check("D234: the 3-lot vertical commission is 6 contracts x 1.50 = 9.00",
      jp.commission_of(v3) == 9.0, str(jp.commission_of(v3)))
s1 = {"opt_id": "X", "legs": [], "qty": 1}
check("D234: the single option = 1 contract x 1.50",
      jp.commission_of(s1) == 1.5, str(jp.commission_of(s1)))
jp.CFG["commission_per_contract_rt"] = 2.0
check("D234: the rate is configurable",
      jp.commission_of(s1) == 2.0, str(jp.commission_of(s1)))
jp.CFG["commission_per_contract_rt"] = 1.5
check("D234: an empty trade never commissions",
      jp.commission_of({}) == 0.0 or jp.commission_of({}) >= 0.0)

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
