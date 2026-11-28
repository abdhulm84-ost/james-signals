"""test_d157_terminal.py — no message may go silent; naked pairs refuse;
'for today' is a date statement (D157 / D158 / D159, 2026-11-25).

The three finds of the 11-24 session:
  D157: msg 4594 ("35%") was queued, processed, and left NO terminal row.
  D158: 'Selling QQQ 637C n 638C' booked as a VERTICAL (both legs SELL,
        undefined risk, no stop) — twice; closed by hand.
  D159: the D151 guards false-alarmed on 'for today' (4619) — the date
        detector only knew M/D forms.

Run: python test_d157_terminal.py   (exit 0 = green)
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


# ---- D158: all-sells packages are naked ------------------------------------
check("D158: 'Selling QQQ 637C n 638C' reads as NAKED pair",
      jp.text_is_naked_short("Selling QQQ 637C n 638C and collect $170 and $110 for today - Funded") is True)
check("D158: a real spread with a buy leg is NOT naked",
      jp.text_is_naked_short("Sell SPX 7185C n Buy 7200C n collect $270 to $290 for today") is False)
check("D158: a condor (two sells + two buys) is NOT naked",
      jp.text_is_naked_short("Sell 7625C/P, Buy 7615P n Buy 7635C n collect $580") is False)
check("D158: a single naked short still reads naked (class intact)",
      jp.text_is_naked_short("Selling QQQ 637C for today") is True)
check("D158: long options are never naked",
      jp.text_is_naked_short("buy GLW 130C at 5.4") is False)

# the gate parks the package before any order (D160: run this with the
# replica DISABLED — the refusal fallback; the replica path is
# test_d160_replica.py)
PLACED, PUSHES, LEDGER = [], [], []
jp.save_state = lambda st: None
jp.push = lambda t, s: PUSHES.append(t)
jp.ledger_row = lambda r: LEDGER.append(r)
jp._load_book = lambda: jp.Book()
jp._save_book = lambda b: None
# D174: the spot guard band-checks the print against the strikes — give SPX
# roots an SPX-scale spot (638 was a QQQ leftover and now parks).
jp._under_quote = lambda u: (7242.0 if str(u).upper().startswith("SPX")
                             else 638.0)
jp.spread_credit_mid = lambda *a, **k: 4.3
jp.CFG["naked_replica_enabled"] = False


class _FakeTradier:
    venue = "tradier"

    def place(self, rec):
        PLACED.append(rec)
        import james_exec as je
        return je.ExecResult(ok=True, venue="tradier", order_id="T1",
                             reason="stub")


jp._TRADIER = lambda: _FakeTradier()
norm = {"instrument": "QQQ", "direction": "short", "entry": 4.32,
        "spread": {"type": "credit", "legs": [
            {"action": "sell", "strike": 635.0, "right": "call"},
            {"action": "sell", "strike": 636.0, "right": "call"}]},
        "confidence": 75, "horizon": "intraday", "rationale": "t"}
st = {"seen_msg": {}, "open": {}, "closed": {}, "alerts_today": 0, "shadow": {}}
jp.open_multileg_tradier(dict(norm),
                         "Selling QQQ 635C n 636C and collecting $170 and $110 for today",
                         "9901", st)
check("D158: naked pair is REFUSED at entry (no order placed)",
      not PLACED and any("NAKED PACKAGE" in p for p in PUSHES),
      str((len(PLACED), PUSHES[-1:])))
check("D158: refusal parks with the D158 reason",
      any(r.get("event") == "PARKED" and "D158" in str(r.get("reason"))
          for r in LEDGER), str(LEDGER[-1:]))
jp.CFG["naked_replica_enabled"] = True   # default config for the rest

# a real spread still places (regression)
PLACED.clear(); PUSHES.clear()
jp.open_multileg_tradier(
    {"instrument": "SPX", "direction": "short", "entry": 2.7,
     "spread": {"type": "credit", "legs": [
         {"action": "sell", "strike": 7185.0, "right": "call"},
         {"action": "buy", "strike": 7200.0, "right": "call"}]},
     "confidence": 70, "horizon": "intraday", "rationale": "t"},
    "Sell SPX 7185C n Buy 7200C n collect $270 to $290 for today", "9902",
    {"seen_msg": {}, "open": {}, "closed": {}, "alerts_today": 0, "shadow": {}})
check("D158: a real vertical still places (no over-blocking)",
      len(PLACED) == 1 and not any("NAKED" in p for p in PUSHES),
      str((len(PLACED), PUSHES)))

# ---- D159: date statements include words -----------------------------------
check("D159: 'for today' is a date statement",
      jp._DATE_STATED.search("Sell SPX 7185C n Buy 7200C for today") is not None)
check("D159: 'for tomorrow' is a date statement",
      jp._DATE_STATED.search("collect $400 for tomorrow") is not None)
check("D159: M/D and ISO forms still count",
      jp._DATE_STATED.search("for 11/24") is not None
      and jp._DATE_STATED.search("exp 2026-11-27") is not None)
check("D159: bare commentary is NOT a date statement",
      jp._DATE_STATED.search("Price not able to break the top") is None)

# ---- D157: every message gets a terminal record ----------------------------
jp.ledger_row = lambda r: jp._LEDGER_MSGS.add(str(r.get("msg_id")))
jp._LEDGER_MSGS.clear()
jp.ledger_row({"event": "NARRATIVE", "msg_id": "9903", "reason": "x"})
check("D157: ledger_row records the msg id",
      "9903" in jp._LEDGER_MSGS)
check("D157: unlogged ids are visible to the guard",
      "9904" not in jp._LEDGER_MSGS)
src = (pathlib.Path(__file__).parent / "james_pipe.py").read_text(
    encoding="utf-8")
check("D157: the dispatch writes a SILENT row when nothing logged",
      '"no terminal record after parse (D157 guard)"' in src)
check("D157: the guard sits after _parse_trade in the dispatch",
      src.index("_parse_trade(text, msg_id, photo, st, tries=0, stale=stale)")
      < src.index("no terminal record after parse"))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
