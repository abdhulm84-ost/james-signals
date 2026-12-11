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
    underlying = "GS"
    qty = 1


res = ex.place(_Rec())
# D269/D290: the covered ordering — the BUY wing opens first (the venue
# sees a covered short; the message order would send the naked sell). The
# package now places ATOMICALLY: one mleg order, the buy wing as its first
# leg (2026-12-11 — the per-leg lane is the fallback only).
check("D202: a 2-leg spread places ATOMICALLY with the right OCC symbols",
      res.ok and len(SENT) == 1
      and (SENT[0][2] or {}).get("order_class") == "mleg"
      and SENT[0][2]["legs"][0]["symbol"] == "GS261201C07365000"
      and SENT[0][2]["legs"][0]["side"] == "buy"
      and SENT[0][2]["legs"][1]["side"] == "sell",
      str([(l.get("symbol"), l.get("side"))
           for l in ((SENT[0][2] or {}).get("legs") or [])] if SENT else SENT))
check("D202: the limit goes out at HIS credit (the D199 discipline; "
      "mleg sign convention: positive = debit, so a credit = negative)",
      SENT and abs(float(SENT[0][2]["limit_price"]) + 7.55) < 1e-9,
      str(SENT[0][2].get("limit_price") if SENT else SENT))

SENT.clear()
res = ex.close({"symbol": "GS", "expiry": "2026-12-01", "qty": 1,
                "direction": "short",
                "legs": [[7350.0, "call", "sell"], [7365.0, "call", "buy"]]},
               limit_price=6.04)
check("D202: the close mirrors the legs ATOMICALLY (the sold side buys back)",
      res.ok and len(SENT) == 1
      and (SENT[0][2] or {}).get("order_class") == "mleg"
      and SENT[0][2]["legs"][0]["side"] == "buy"
      and SENT[0][2]["legs"][1]["side"] == "sell",
      str([(l.get("symbol"), l.get("side"))
           for l in ((SENT[0][2] or {}).get("legs") or [])] if SENT else SENT))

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

# ---- 4. the D203 ticker guard (the index roots never trade on Alpaca) -----
class _RecSPX(_Rec):
    underlying = "SPXW"


SENT.clear()
res = ex.place(_RecSPX())
# D205: the D203 blocklist was WRONG (Alpaca accepted SPXW overnight) —
# the venue decides now; the index roots carry only an advisory note.
check("D205: the index roots ATTEMPT (the venue decides — no pre-refusal)",
      res.ok and "index root" in str(res.reason), str(res.reason))
check("D205: the equity roots still trade (GS-class)",
      ex.place(_Rec()).ok, "GS-class root refused")


SENT.clear()
res = ex.close({"opt_id": "GS 261204C00830000", "direction": "long",
                "qty": 1, "expiry": "2026-12-04"}, limit_price=10.6)
check("D205: the single-option close parses the opt_id into the OCC",
      res.ok and SENT and SENT[0][2]["symbol"] == "GS261204C00830000"
      and SENT[0][2]["side"] == "sell", str(res.reason))

# ---- 5. the auto-failover flip (the config side only; the restart stubbed)
import sandbox_probe as sp
import subprocess as _sp
_tmp_cfg = pathlib.Path("_t_d202_config.json")
_tmp_cfg.write_text('{"option_venue": ""}', encoding="utf-8")
_orig_cfg, _orig_run = sp.CFG, sp.subprocess.run
sp.CFG = _tmp_cfg
sp.subprocess.run = lambda *a, **k: None
res = sp.flip_to_alpaca()
_c = json.loads(_tmp_cfg.read_text(encoding="utf-8")) if False else     __import__("json").loads(_tmp_cfg.read_text(encoding="utf-8"))
check("D203: the auto-flip sets option_venue=alpaca in the config",
      res == "ok" and _c.get("option_venue") == "alpaca", f"{res} {_c}")
sp.CFG, sp.subprocess.run = _orig_cfg, _orig_run
_tmp_cfg.unlink(missing_ok=True)

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
