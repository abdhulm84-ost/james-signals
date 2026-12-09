"""test_d151_expiry.py — a guessed expiry never trades (D206); resend
conflicts alarm loudly.

The incident (TL4567, 2026-11-23): an image-only message had NO visible
expiry (the date line was cut off), the vision returned null, and the
resolver's next-Friday FALLBACK silently booked 11/27. His text twin said
"for 11/24", his exit said "today's n tomorrow" — the scope decision kept a
wrong-contract position and it rode to the stop (mark 15.50, ~-$700 bound)
while his real 11/24 contract settled a winner.

Three layers (all alert-class, none destructive):
  1. the image prompt: NEVER guess a cut-off date (james_images.py)
  2. D206: the no-date fallback PARKS — the guess is loud and REFUSED,
     never booked (a wrong trade is worse than a missed one)
  3. a re-send carrying an explicit text expiry different from the booked
     one: ⚠️ EXPIRY CONFLICT alarm

Run: python test_d151_expiry.py   (exit 0 = green)
"""
import datetime as dt
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp          # noqa: E402

FAILS = []
PUSHES, LEDGER = [], []
jp.save_state = lambda st: None
# D40 clock-pin: this file proves the GUESS path (the next-Friday
# fallback) — the D221 context-expiry must not leak in, so the
# session reads shut.
jp.market_open_now = lambda: False
jp.push = lambda t, s: PUSHES.append(t)
jp.ledger_row = lambda r: LEDGER.append(r)
jp._load_book = lambda: jp.Book()
jp._save_book = lambda b: None
jp._under_quote = lambda u: 7240.0
jp.spread_credit_mid = lambda *a, **k: None
PLACED = []


class _FakeTradier:
    venue = "tradier"

    def place(self, rec):
        PLACED.append(rec)
        return type("R", (), {"ok": True, "reason": "", "order_id": "T1"})()


jp._TRADIER_INST = _FakeTradier()


def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)


_FUTD = jp.us_today() + dt.timedelta(days=3)
FUT = _FUTD.isoformat()
FUT_TXT = f"{_FUTD.month}/{_FUTD.day}"
LEGS = [{"action": "sell", "strike": 7290.0, "right": "call"},
        {"action": "buy", "strike": 7305.0, "right": "call"}]


def fresh_st():
    return {"seen_msg": {}, "open": {}, "closed": {}, "alerts_today": 0,
            "shadow": {}}


# ---- 2. the fallback guess is REFUSED (D206), never booked ---------------
# an image-style message: no text date, no brain expiry -> the next-Friday
# guess is a wrong-contract risk and the entry PARKS (the D221 session
# context is pinned shut above, so the guess path is what runs).
nf = str(jp.next_friday(jp.us_today()))
PUSHES.clear(); LEDGER.clear()
norm = {"instrument": "SPX", "direction": "short", "entry": 8.0,
        "spread": {"type": "credit", "legs": LEGS}, "confidence": 55,
        "horizon": "intraday", "rationale": "t"}
st = fresh_st()
jp.open_multileg_tradier(dict(norm), "Sell SPX 7290C n Buy 7305C and collect $800",
                         "9801", st)
check("D206: the date-less fallback PARKS — the guess never trades",
      any("PARKED" in p and "D206" in p for p in PUSHES) and not PLACED,
      str(PUSHES[-1:]))
check("D151: the refused guess is recorded in the ledger",
      any(r.get("event") == "EXPIRY_GUESS" for r in LEDGER))
check("D206: nothing is booked — the %s guess is not a position" % nf,
      not st.get("open"), str(list(st.get("open", {}))))

# a text date present -> NO guess alert
PUSHES.clear(); LEDGER.clear()
st2 = fresh_st()
jp.open_multileg_tradier(dict(norm),
                         f"Sell SPX 7290C n Buy 7305C and collect $800 for {FUT_TXT}",
                         "9802", st2)
check("D151: an explicit text date never alerts",
      not any("EXPIRY GUESSED" in p for p in PUSHES), str(PUSHES))

# ---- 3. resend expiry conflict is loud -----------------------------------
PUSHES.clear(); LEDGER.clear()
st3 = fresh_st()
st3["open"]["TL9"] = {"id": "TL9", "instrument": "SPXW", "symbol": "SPXW",
                      "status": "open_tradier", "qty": 1, "entry": 8.0,
                      "expiry": "2026-11-27",   # the D151 incident booking
                      "legs": [(7290.0, "call", "sell"), (7305.0, "call", "buy")]}
# the text twin arrives with the REAL expiry -> must alarm
jp.open_multileg_tradier(dict(norm),
                         "Sell SPX 7290C n Buy 7305C and collect $800 for 11/24",
                         "9803", st3)
check("D151: resend with a DIFFERENT text expiry pushes ⚠️ EXPIRY CONFLICT",
      any("EXPIRY CONFLICT" in p for p in PUSHES), str(PUSHES[-1:]))
check("D151: conflict recorded in the ledger",
      any(r.get("event") == "EXPIRY_CONFLICT" for r in LEDGER))
check("D151: still no duplicate opened (ack policy intact)",
      len(st3["open"]) == 1 and "TL9" in st3["open"], str(list(st3["open"])))

# matching expiry -> silent
PUSHES.clear()
st4 = fresh_st()
st4["open"]["TL8"] = {"id": "TL8", "instrument": "SPXW", "symbol": "SPXW",
                      "status": "open_tradier", "qty": 1, "entry": 8.0,
                      "expiry": FUT,
                      "legs": [(7290.0, "call", "sell"), (7305.0, "call", "buy")]}
jp.open_multileg_tradier(dict(norm),
                         f"Sell SPX 7290C n Buy 7305C and collect $800 for {FUT_TXT}",
                         "9804", st4)
check("D151: matching text expiry stays silent",
      not any("EXPIRY CONFLICT" in p for p in PUSHES), str(PUSHES))

# ---- 1. the prompt layer --------------------------------------------------
img_src = (pathlib.Path(__file__).parent / "james_images.py").read_text(
    encoding="utf-8")
check("D151: image prompt forbids guessing a cut-off expiry",
      "NEVER guess" in img_src and "D151" in img_src)


# ---- D152: empty legs signature must never match an open position --------
PUSHES.clear(); LEDGER.clear(); PLACED.clear()
st5 = fresh_st()
st5["open"]["TL7"] = {"id": "TL7", "instrument": "SPXW", "symbol": "SPXW",
                      "status": "open_tradier", "qty": 1, "entry": 4.3,
                      "expiry": "2026-11-23",
                      "legs": [(7060.0, "put", "sell"), (7050.0, "put", "buy")]}
# a metals-style commentary with NO parseable legs (the 4548 incident)
jp.open_multileg_tradier(dict(norm),
                         "reversal on all Metals - GC, HG and SI and a huge move",
                         "9806", st5)
check("D152: no-legs message never acks as a resend of a legged position",
      not any(r.get("event") == "RESEND" for r in LEDGER)
      and not any("SIM" in k for k in (st5.get("shadow") or {})),
      str(LEDGER[-1:] + [list(st5.get("shadow") or {})]))

check("D152: image prompt demands the AVERAGE CREDIT line, not the mark",
      "Average credit" in (pathlib.Path(__file__).parent / "james_images.py")
      .read_text(encoding="utf-8"))


# ---- D152: ack fine, but NO shadow verdict without entry evidence --------
PUSHES.clear(); LEDGER.clear(); PLACED.clear()
st5 = fresh_st()
st5["open"]["TL7"] = {"id": "TL7", "instrument": "SPXW", "symbol": "SPXW",
                      "status": "open_tradier", "qty": 1, "entry": 4.3,
                      "expiry": "2026-11-23",
                      "legs": [(7060.0, "put", "sell"), (7050.0, "put", "buy")]}
# the 4548 incident: card-hallucinated legs MATCHING the open position but
# zero entry evidence in the message (metals commentary)
norm_h = {"instrument": "SPX", "direction": "short", "entry": 4.3,
          "spread": {"type": "credit", "legs": [
              {"action": "sell", "strike": 7060.0, "right": "put"},
              {"action": "buy", "strike": 7050.0, "right": "put"}]},
          "confidence": 55, "horizon": "intraday", "rationale": "t"}
jp.open_multileg_tradier(dict(norm_h),
                         "reversal on all Metals - GC, HG and SI and a huge move",
                         "9806", st5)
check("D152: evidence-less ack still dedupes (no duplicate position)",
      len(st5["open"]) == 1 and "TL7" in st5["open"], str(list(st5["open"])))
check("D152: evidence-less ack creates NO shadow verdict",
      not (st5.get("shadow") or {}), str(list(st5.get("shadow") or {})))

# with entry evidence (text legs) the shadow machinery still works
PUSHES.clear(); LEDGER.clear()
st6 = fresh_st()
st6["open"]["TL6"] = {"id": "TL6", "instrument": "SPXW", "symbol": "SPXW",
                      "status": "open_tradier", "qty": 1, "entry": 4.3,
                      "expiry": "2026-11-23",
                      "legs": [(7060.0, "put", "sell"), (7050.0, "put", "buy")]}
jp.open_multileg_tradier(dict(norm_h),
                         f"Sell SPX 7060P n Buy 7050P n collect $430 for {FUT_TXT}",
                         "9807", st6)
check("D152: evidence-full resend still shadows (ack policy intact)",
      "SIM9807" in (st6.get("shadow") or {}), str(list(st6.get("shadow") or {})))

check("D152: image prompt demands the AVERAGE CREDIT line, not the mark",
      "Average credit" in (pathlib.Path(__file__).parent / "james_images.py")
      .read_text(encoding="utf-8"))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)


