"""test_d278_runway_entry.py — the fill-lag RUNWAY carve (2026-12-10, the
user: "this can be risky as it shud trade tomorrow not much time ... but
12/18 is what something we can trade as it time to analysis with best
possible entry").

D278: the multi-day fill-lag class (the expiry >= 3 sessions out) still
ENTERS — at HIS number (the fill-or-nothing limit, the D199), 1 lot (the
bounded risk). The short-dated (the next-day/0DTE) keeps the D275
score-only line ("not much time"). The entry moment-vs-runway split is
the user's rule: the time has passed for the MOMENT, but the multi-day
window still has the analysis room.

Run: python test_d278_runway_entry.py   (exit 0 = green)
"""
import datetime
import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp                     # noqa: E402

FAILS = []
PLACED = []


def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)


class _FE:
    venue = "alpaca"

    def place(self, rec):
        PLACED.append(rec)

        class R:
            ok, order_id, venue, reason, fill_price = True, "T", "alpaca", "s", None
        return R()

    def order_fill(self, o):
        return "filled", 2.53

    def cancel(self, o):
        return True, "x"

    def close(self, t, limit_price=None, qty=None):
        return True, "x"


jp.save_state = lambda st: None
jp.push = lambda t, s: None
jp.ledger_row = lambda r: None
jp._under_quote = lambda u: 434.55
jp.bbc = lambda: type("B", (), {"get_quote": staticmethod(lambda i: 434.55)})()
jp.spread_credit_mid = lambda u, e, l: None
jp._load_book = lambda: jp.Book()
jp._save_book = lambda b: None
jp._TRADIER_INST = _FE()
jp._TRADIER = lambda: _FE()
jp.market_open_now = lambda: True
jp.us_session_for_today = lambda: datetime.date(2026, 12, 9)
jp.us_today = lambda: datetime.date(2026, 12, 9)

_photo = pathlib.Path(tempfile.gettempdir()) / "d278_ticket.jpg"
_photo.write_bytes(b"\xff\xd8\xff\xe0fake")

AMD = ("Sell AMD 440P n Buy AMD 435P n collect $253 for 12/18")


def run(expiry, filled=True):
    PLACED.clear()
    jp.extract_image_fields = lambda photo, cfg: {
        "underlying": "AMD", "strikes": [440, 435], "qty": 5,
        "expiry": expiry, "fill_price": 2.53, "credit": 2.53,
        "filled": filled,
        "message_on_image": (
            ("BUY TO OPEN 5 AMD 435.000 P %s SELL TO OPEN "
             "5 AMD 440.000 P %s CREDIT at 2.45 FILLED with "
             "10 filled at average -2.53" % (expiry, expiry))
            if filled else
            ("BUY TO OPEN 5 AMD 435.000 P %s SELL TO OPEN "
             "5 AMD 440.000 P %s CREDIT at 2.45 DAY" % (expiry, expiry)))}
    jp.hermes_parse = lambda t, photo=None: {
        "instrument": "AMD", "direction": "long", "action": "entry",
        "entry": 2.53, "stop": None, "targets": [], "confidence": 85,
        "horizon": "swing", "rationale": "", "trim": None,
        "spread": {"legs": [{"strike": 440, "right": "p", "action": "sell",
                             "qty": 1},
                            {"strike": 435, "right": "p", "action": "buy",
                             "qty": 1}]},
        "option": None, "expiry": expiry}
    st = {"seen_msg": {}, "open": {}, "closed": {}, "alerts_today": 0}
    jp.process_message(AMD, "d278", 0, str(_photo), st)
    return st


# (1) the RUNWAY class (12/18 = 9 days out): the entry RIDES — 1 lot
st = run("2026-12-18")
check("the multi-day fill-lag class ENTERS (the runway carve)",
      len(PLACED) == 1, f"placed={len(PLACED)}")
if PLACED:
    _r = PLACED[0]
    check("the runway entry is capped at 1 lot",
          int(getattr(_r, "qty", 0) or 0) == 1,
          str(getattr(_r, "qty", None)))
    check("the entry rides at HIS number (the credit)",
          float(getattr(_r, "credit", 0) or 0) == 2.53,
          str(getattr(_r, "credit", None)))

# (2) the SHORT-DATED class (12/11 = 2 days out): score-only (D275)
st2 = run("2026-12-11")
check("the next-day fill-lag class stays score-only", not PLACED,
      f"placed={len(PLACED)}")

# (3) the unfilled ticket is unaffected (the entry moment is live)
st3 = run("2026-12-11", filled=False)
check("the UN-filled ticket still enters regardless of the runway",
      len(PLACED) == 1, f"placed={len(PLACED)}")

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)