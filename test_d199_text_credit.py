"""test_d199_text_credit.py — his TEXT credit is his price (D199).

Incident (2026-11-30, msg 4795): his text said "collect $945 to $935" and
the mid-repair rebased the credit to the 6.20 market — the order then
crossed at 6.20 (34% below his ask) and every gate downstream (drift,
quality) read the market against itself. Rule: the mid-repair is for
IMAGE-sourced misreads ONLY (the 4685 class: a shot misread 0.2 against a
mid of ~8). A TEXT-stated credit is HIS words — the D35/D179 text-wins
doctrine — and becomes the order's limit price (fill-or-nothing at his
number, the way he fills).

Run: python test_d199_text_credit.py   (exit 0 = green)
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


PLACED, LEDGER, PUSHES = [], [], []
jp.save_state = lambda st: None
jp.push = lambda t, s: PUSHES.append(t)
jp.ledger_row = lambda r: LEDGER.append(r)
jp._load_book = lambda: jp.Book()
jp._save_book = lambda b: None
jp._under_quote = lambda u: 7312.0
jp.spread_credit_mid = lambda *a, **k: 6.2
jp._tradier_close_status = lambda oid: ("filled", 6.2)
jp.time.sleep = lambda s: None
jp.us_session_for_today = lambda: __import__("datetime").date(2026, 11, 30)
jp.us_today = lambda: __import__("datetime").date(2026, 11, 30)
import entry_confidence as _ec
_ec.advise = lambda *a, **k: {}      # the conf is not under test here


class _FakeTradier:
    venue = "tradier"

    def place(self, rec):
        PLACED.append(rec)
        import james_exec as je
        return je.ExecResult(ok=True, venue="tradier", order_id="T1",
                             reason="stub")


jp._TRADIER = lambda: _FakeTradier()

LEGS = {"type": "credit", "legs": [
    {"action": "sell", "strike": 7340.0, "right": "call"},
    {"action": "buy", "strike": 7360.0, "right": "call"}]}


def door(norm_extra, text):
    PLACED.clear(); LEDGER.clear(); PUSHES.clear()
    st = {"seen_msg": {}, "open": {}, "closed": {}, "alerts_today": 0,
          "shadow": {}}
    base = {"instrument": "SPXW", "direction": "short", "entry": 6.2,
            "spread": dict(LEGS)}
    base.update(norm_extra)
    jp.open_multileg_tradier(base, text, "9960", st)
    return list(PLACED), list(LEDGER)


# ---- 1. the 4795 class: a TEXT credit survives the repair --------------
pl, led = door({"his_credit": 9.45, "entry": 9.45},
               "Sell SPX 7340C n Buy 7360C n collect $945 to $935 for today")
check("D199: the text credit 9.45 is NOT rebased to the 6.20 market",
      not any(r.get("event") == "CREDITFIX" for r in led),
      str([r.get("event") for r in led]))
check("D199: the entry keeps his number (the order is at HIS price)",
      pl and abs(float(getattr(pl[0], "price", None)
                       or getattr(pl[0], "limit_price", None) or 0) - 9.45) < 0.51
      or (pl and abs(float((pl[0].entry if hasattr(pl[0], "entry") else 0) or 0)
                     - 9.45) < 0.51)
      or any(abs(float(r.get("entry") or 0) - 9.45) < 0.51 for r in led),
      str([(getattr(p, "price", None), getattr(p, "limit_price", None))
           for p in pl] + [r.get("entry") for r in led][:3]))

# ---- 2. the 4685 class: an IMAGE misread still repairs -----------------
jp.spread_credit_mid = lambda *a, **k: 8.0
pl, led = door({"entry": 0.2, "his_credit": 0.2,
                "credit_from_image": 0.2, "img_strikes": [7340.0, 7360.0]},
               "Sell SPX 7340C n Buy 7360C")
check("D199: an image misread (0.2 vs the mid 8.0) still repairs",
      any(r.get("event") == "CREDITFIX" for r in led),
      str([r.get("event") for r in led]))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
