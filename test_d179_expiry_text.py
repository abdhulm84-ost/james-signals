"""test_d179_expiry_text.py — the text date corrects a GUESSED expiry (D179).

TL4711 (2026-11-27): the image-only message 4711 carried no date -> the
next-Friday GUESS booked 12/04 (loudly: EXPIRY GUESSED). Its text twin 4712
('for today' = 11/27) arrived 8 seconds later, matched the same structure,
and was deduped — the conflict ALARMED but the wrong rest stood (the TL4702
repeat; the rest was still resting). D179: while a guessed booking is still a
REST, the TEXT date wins — cancel it and re-place through place.txt. A FILLED
wrong-expiry position only alarms (flipping a live position on an inference
is its own wrong trade). A re-call whose date MATCHES is the D219 ADD (the
plain re-send ack is gone) — and it never triggers the correction.

Run: python test_d179_expiry_text.py   (exit 0 = green)
"""
import datetime
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp          # noqa: E402

FAILS = []


def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)


PLACED, PUSHES, ROWS, CANCELLED = [], [], [], []
jp.save_state = lambda st: None
jp.push = lambda t, s: PUSHES.append(t)
jp.ledger_row = lambda r: ROWS.append(r)
jp._load_book = lambda: jp.Book()
jp._save_book = lambda b: None
jp._under_quote = lambda u: 7242.0
jp.spread_credit_mid = lambda *a, **k: 6.5
jp._tradier_close_status = lambda oid: ("filled", 6.5)
jp.time.sleep = lambda s: None
# D146: pin the clock — 'for today' must resolve to the fixture's Friday
jp.us_session_for_today = lambda: datetime.date(2026, 11, 27)
jp.us_today = lambda: datetime.date(2026, 11, 27)
# D40 clock-pin family: the session reads OPEN — the 11/27 fixtures model an
# in-session arrival (D238 parks the 0DTE only after the bell).
jp.market_open_now = lambda: True
try:
    import entry_confidence as _ec
    _ec.advise = lambda *a, **k: {}
except Exception:
    pass


class _FakeTradier:
    venue = "tradier"

    def place(self, rec):
        PLACED.append(rec)
        import james_exec as je
        return je.ExecResult(ok=True, venue="tradier", order_id="T2",
                             reason="stub")

    def cancel(self, oid):
        CANCELLED.append(oid)
        return True, ""


jp._TRADIER = lambda: _FakeTradier()
jp.PLACE = pathlib.Path("_t_place179.txt")
if jp.PLACE.exists():
    jp.PLACE.unlink()

TEXT = "Sell SPX 7310C n Buy 7325C n collect $620 for today"
NORM = {"instrument": "SPXW", "direction": "short", "entry": 6.5,
        "spread": {"type": "credit", "legs": [
            {"action": "sell", "strike": 7310.0, "right": "call"},
            {"action": "buy", "strike": 7325.0, "right": "call"}]}}


def _st(status="pending_entry", guessed=True, exp="2026-12-04"):
    pos = {"id": "TL1", "instrument": "SPXW", "symbol": "SPXW",
           "status": status, "executor": "tradier", "direction": "short",
           "qty": 1, "entry": 6.5, "expiry": exp, "order_id": "O1",
           "legs": [[7310.0, "call", "sell"], [7325.0, "call", "buy"]]}
    if guessed:
        pos["expiry_guessed"] = True
    return {"seen_msg": {}, "open": {"TL1": pos}, "closed": {},
            "alerts_today": 0, "shadow": {}}


# ---- 1. a GUESSED rest + the text twin -> corrected ------------------------
st = _st()
jp.open_multileg_tradier(dict(NORM), TEXT, "4712", st)
check("D179: the wrong-expiry REST is cancelled at the venue",
      CANCELLED == ["O1"], str(CANCELLED))
check("D179: the guessed rest is voided (closed, pnl 0, loud note)",
      "TL1" in st.get("closed", {})
      and st["closed"]["TL1"].get("pnl") == 0.0
      and "D179" in str(st["closed"]["TL1"].get("fill_note")),
      str(st.get("closed", {}).get("TL1", {}).get("fill_note")))
check("D179: a re-place is queued through place.txt with the TEXT date",
      jp.PLACE.exists()
      and json.loads(jp.PLACE.read_text(encoding="utf-8").strip().splitlines()[-1])
         ["norm"].get("expiry") == "2026-11-27",
      jp.PLACE.read_text(encoding="utf-8") if jp.PLACE.exists() else "no file")
check("D179: the correction is loud (CORRECTED push + EXIT row)",
      any("EXPIRY CORRECTED" in p for p in PUSHES)
      and any(r.get("event") == "EXIT" for r in ROWS),
      str((PUSHES[:1], ROWS[-1:])))
check("D179: no duplicate order opened for this message (the door returned)",
      not PLACED, str(len(PLACED)))

# ---- 2. a FILLED wrong-expiry position only alarms ------------------------
PLACED.clear(); PUSHES.clear(); ROWS.clear(); CANCELLED.clear()
if jp.PLACE.exists():
    jp.PLACE.unlink()
st = _st(status="open_tradier")
jp.open_multileg_tradier(dict(NORM), TEXT, "4713", st)
check("D179: a FILLED wrong-expiry position is NOT auto-flipped",
      not CANCELLED and "TL1" in st.get("open", {})
      and not jp.PLACE.exists(),
      str((CANCELLED, list(st.get("open", {})))))
check("D179: the filled case alarms loudly (WRONG EXPIRY FILLED)",
      any("WRONG EXPIRY FILLED" in p for p in PUSHES), str(PUSHES[:1]))

# ---- 3. a REAL (read, not guessed) expiry conflict keeps the alarm only ---
PLACED.clear(); PUSHES.clear(); ROWS.clear(); CANCELLED.clear()
st = _st(guessed=False, exp="2026-11-20")     # a read image date, not a guess
jp.open_multileg_tradier(dict(NORM), TEXT, "4714", st)
check("D179: a non-guessed conflict is evidence-vs-evidence — alarm only",
      not CANCELLED and "TL1" in st.get("open", {})
      and any("EXPIRY CONFLICT" in p for p in PUSHES),
      str((CANCELLED, PUSHES[:1])))

# ---- 4. matching dates -> the D219 ADD, no correction ---------------------
PLACED.clear(); PUSHES.clear(); ROWS.clear(); CANCELLED.clear()
st = _st(guessed=False, exp="2026-11-27")
jp.open_multileg_tradier(dict(NORM), TEXT, "4715", st)
_pos = st.get("open", {}).get("TL1") or {}
check("D179: a matching expiry triggers NO correction (no cancel/re-place)",
      not CANCELLED and not jp.PLACE.exists(), str(CANCELLED))
check("D219: the fresh re-call with a matching date is the ADD (not an ack)",
      bool(_pos.get("adds")) and len(PLACED) == 1,
      str((_pos.get("adds"), len(PLACED))))
check("D219: the add lands on the open position (+1, the proof-period cap)",
      _pos.get("qty") == 2, str(_pos.get("qty")))

if jp.PLACE.exists():
    jp.PLACE.unlink()
print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
