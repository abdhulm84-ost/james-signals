"""test_d177_exit_claim.py — a gain claim may not close at a loss (D177).

msg 4750 (2026-11-27): '65% on rut bear calls, trim 80%' claimed +65% while
our mark said the package was UP from entry — we closed TL4709 at 15.50
against a claim that implied ~6-10 (a real-price read: +$350..750, not
-$205). The three-way exit check: HIS CLAIM vs OUR MARK vs the print (the
D140 anchor caps the fill; D175 gave RUT a print). A gain claim + a LOSS
mark = a contradiction: do not fill, alarm, hold for review.

Run: python test_d177_exit_claim.py   (exit 0 = green)
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp          # noqa: E402

FAILS = []


def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)


EXECUTED, PUSHES, ROWS = [], [], []
jp.save_state = lambda st: None
jp.push = lambda t, s: PUSHES.append(t)
jp.ledger_row = lambda r: ROWS.append(r)
jp._lc_finish = lambda *a, **k: None
jp.time.sleep = lambda s: None
jp.resolve_exit = lambda norm, text="", msg_id="", positions=None: (
    None, "stub", list((positions or {}).values()), "stub")
jp.execute_exit_action = lambda ea, matched, norm, msg_id, st: EXECUTED.append(
    [t["id"] for t in matched])

_MARK = {"v": 15.50}
jp.spread_mark = lambda t: _MARK["v"]
jp.opt_mark = lambda t: _MARK["v"]
jp.quote_for = lambda t: _MARK["v"]


def _st():
    t = {"id": "TLR", "instrument": "RUTW", "symbol": "RUTW",
         "status": "open_tradier", "executor": "tradier", "direction": "short",
         "qty": 1, "entry": 13.45, "expiry": "2026-11-27", "stop": None,
         "targets": [],
         "legs": [[2725.0, "call", "sell"], [2735.0, "call", "buy"],
                  [2740.0, "call", "sell"], [2750.0, "call", "buy"]]}
    return {"seen_msg": {}, "open": {"TLR": t}, "closed": {},
            "alerts_today": 0, "shadow": {}}


# ---- 1. claim +65%, mark says a LOSS -> HELD (the 4750 incident) ----------
EXECUTED.clear(); PUSHES.clear(); ROWS.clear()
_MARK["v"] = 15.50                      # entry 13.45 -> mark 15.50 = -15%
jp.handle_exit_update("exit", {"instrument": "RUTW"}, "4750", _st(),
                      "65% on rut bear calls, trim 80%")
check("D177: a gain claim with a LOSS mark does NOT close (held)",
      not EXECUTED, str(EXECUTED))
check("D177: the contradiction is pushed (CLAIM CONFLICT)",
      any("CLAIM CONFLICT" in p for p in PUSHES), str(PUSHES[:1]))
check("D177: the contradiction is recorded (CLAIM_CONFLICT row)",
      any(r.get("event") == "CLAIM_CONFLICT" for r in ROWS), str(ROWS[-1:]))

# ---- 2. the claim AGREES with the mark (a real gain) -> closes ------------
EXECUTED.clear(); PUSHES.clear()
_MARK["v"] = 6.0                        # entry 13.45 -> mark 6.00 = +55%
jp.handle_exit_update("exit", {"instrument": "RUTW"}, "4750", _st(),
                      "65% on rut bear calls, trim 80%")
check("D177: a claim that agrees with the mark still closes (no over-block)",
      EXECUTED and EXECUTED[0] == ["TLR"], str(EXECUTED))

# ---- 3. 'trim 80%' is a TRIM SIZE, not a claim -> still closes ------------
EXECUTED.clear(); PUSHES.clear()
_MARK["v"] = 15.50                      # a loss — but no claim to contradict
jp.handle_exit_update("exit", {"instrument": "RUTW"}, "4751", _st(),
                      "trim 80% on rut bear calls")
check("D177: a trim-size % is not read as a gain claim (still closes)",
      EXECUTED and EXECUTED[0] == ["TLR"], str((EXECUTED, PUSHES[:1])))

# ---- 4. no % at all -> no guard, closes ----------------------------------
EXECUTED.clear()
jp.handle_exit_update("exit", {"instrument": "RUTW"}, "4752", _st(),
                      "Pl book gains on rut bear calls")
check("D177: a plain exit with no claim still closes",
      EXECUTED and EXECUTED[0] == ["TLR"], str(EXECUTED))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
