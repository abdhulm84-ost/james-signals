"""test_d202_alpaca_exec.py — the Alpaca failover venue (D202).

Tradier's sandbox died its last day (the D201 reject spam); the user's
backup is Alpaca paper (options level 3, $100k options BP — verified
live 2026-12-01). The adapter mirrors the Tradier surface so the pipe
flips with one config key ("option_venue": "alpaca"). The OCC builder is
the user's own reference format (the AMD-Executor).

Run: python test_d202_alpaca_exec.py   (exit 0 = green)
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import alpaca_exec as ax          # noqa: E402
import james_pipe as jp           # noqa: E402

FAILS = []


def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)


# ---- 1. the OCC builder (the user's reference format) ---------------------
check("D202: the OCC symbol matches the AMD-Executor format",
      ax.build_occ_symbol("SPXW", "2026-12-01", "call", 7350.0)
      == "SPXW261201C07350000",
      ax.build_occ_symbol("SPXW", "2026-12-01", "call", 7350.0))
check("D202: puts + fractional strikes pad correctly",
      ax.build_occ_symbol("SPY", "2026-12-04", "put", 650.5)
      == "SPY261204P00650500",
      ax.build_occ_symbol("SPY", "2026-12-04", "put", 650.5))

# ---- 2. the order surface (the HTTP stubbed) ------------------------------
SENT = []
ex = ax.AlpacaOptionsExecutor()
ex._call = lambda m, p, b=None: (
    SENT.append((m, p, b)) or
    {"ok": True, "status": 200, "data": {"id": "A1"}})


class _Leg:
    def __init__(self, k, r, a, q=1):
        self.strike, self.right, self.action, self.qty = k, r, a, q


class _Rec:
    legs = [_Leg(7350.0, "call", "sell"), _Leg(7365.0, "call", "buy")]
    expiry = "2026-12-01"
    direction = "short"
    credit = 7.55
    underlying = "SPXW"
    qty = 1


res = ex.place(_Rec())
check("D202: a 2-leg spread submits per-leg with the right OCC symbols",
      res.ok and len(SENT) == 2
      and SENT[0][2]["symbol"] == "SPXW261201C07350000"
      and SENT[0][2]["side"] == "sell" and SENT[1][2]["side"] == "buy",
      str([(s[2].get("symbol"), s[2].get("side")) for s in SENT]))
check("D202: the limit goes out at HIS credit (the D199 discipline)",
      abs(float(SENT[0][2]["limit_price"]) - 7.55) < 1e-9,
      str(SENT[0][2]))

SENT.clear()
res = ex.close({"symbol": "SPXW", "expiry": "2026-12-01", "qty": 1,
                "legs": [[7350.0, "call", "sell"], [7365.0, "call", "buy"]]},
               limit_price=6.04)
check("D202: the close mirrors the legs (the sold side buys back)",
      res.ok and len(SENT) == 2
      and SENT[0][2]["side"] == "buy" and SENT[1][2]["side"] == "sell",
      str([(s[2].get("symbol"), s[2].get("side")) for s in SENT]))

# ---- 3. the factory switch (fail-safe to Tradier) ------------------------
jp._TRADIER_INST = None
jp._is_test_run = lambda: False
jp.CFG["option_venue"] = "alpaca"
inst = jp._TRADIER()
check("D202: the config key flips the venue to Alpaca",
      getattr(inst, "venue", "") == "alpaca", str(getattr(inst, "venue", "")))
jp._TRADIER_INST = None
jp.CFG["option_venue"] = ""
inst = jp._TRADIER()
check("D202: unset/other -> Tradier remains the default (fail-safe)",
      getattr(inst, "venue", "") != "alpaca", str(getattr(inst, "venue", "")))
jp._TRADIER_INST = None
jp._is_test_run = lambda: True   # restore the D132 behaviour

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
