"""test_d275_fill_lag.py — a POSTED FILL scores, never trades
(2026-12-10, the user: "when he posted already the entry ... it is not
correct to predict the entry as the time has passed").

The fill-lag doctrine: the entry moment is HIS FILL. A message that carries
the entry as DONE (the "FILLED with N filled" ticket) is the score-only
class — the UW prediction becomes the shadow record, never an order. An
UN-filled 'TO OPEN' ticket stays order evidence (the entry moment can still
be captured at his price, fill-or-nothing).

Run: python test_d275_fill_lag.py   (exit 0 = green)
"""
import datetime
import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp                     # noqa: E402

FAILS = []


def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)


# ---- unit: the merge carries the fill flag --------------------------
card = {}
jp._merge_img_into_card(card, {"filled": True, "qty": 5})
check("the fill flag lands on the card", card.get("img_fill") is True, str(card))
card2 = {}
jp._merge_img_into_card(card2, {"filled": False, "qty": 5})
check("an unfilled ticket sets no flag", not card2.get("img_fill"), str(card2))

# ---- end-to-end ----------------------------------------------------
jp.save_state = lambda st: None
jp.push = lambda t, s: None
jp.ledger_row = lambda r: None
jp._under_quote = lambda u: 42.0
jp.bbc = lambda: type("B", (), {"get_quote": staticmethod(lambda i: 42.0)})()
jp.spread_credit_mid = lambda u, e, l: None
jp._load_book = lambda: jp.Book()
jp._save_book = lambda b: None
jp.signal_scorecard = None

PLACED = []


class _FE:
    venue = "alpaca"

    def place(self, rec):
        PLACED.append(rec)

        class R:
            ok, order_id, venue, reason, fill_price = True, "T", "alpaca", "s", None
        return R()

    def order_fill(self, o):
        return "filled", 0.4

    def cancel(self, o):
        return True, "x"

    def close(self, t, limit_price=None, qty=None):
        return True, "x"


jp._TRADIER_INST = _FE()
jp._TRADIER = lambda: _FE()
# the clock family: keep the fixture's 12/11 expiry inside the session
jp.market_open_now = lambda: True
jp.us_session_for_today = lambda: datetime.date(2026, 12, 9)
jp.us_today = lambda: datetime.date(2026, 12, 9)

_photo = pathlib.Path(tempfile.gettempdir()) / "d275_ticket.jpg"
_photo.write_bytes(b"\xff\xd8\xff\xe0fake")


def _card():
    return {"instrument": None, "direction": "long", "action": "entry",
            "entry": 0.4, "stop": None, "targets": [], "confidence": 50,
            "horizon": "", "rationale": "", "trim": None, "spread": None,
            "option": {"underlying": "DRAM", "strike": 41.5, "right": "call",
                       "expiry": "2026-12-11"}}


def run(img):
    PLACED.clear()
    jp.extract_image_fields = lambda photo, cfg: dict(img)
    jp.hermes_parse = lambda t, photo=None: _card()
    st = {"seen_msg": {}, "open": {}, "closed": {}, "alerts_today": 0}
    jp.process_message("", "d275", 0, str(_photo), st)
    return st


# (1) the FILLED ticket: score-only — the entry moment has passed
st = run({"underlying": "DRAM", "strikes": [41.5], "qty": 5, "expiry": "2026-12-11",
          "fill_price": 0.4, "credit": 0.4, "filled": True,
          "message_on_image": "BUY TO OPEN 5 DRAM 41.500 C 12/09/26 "
                              "LIMIT at 0.41 DAY FILLED with 5 filled "
                              "at average 0.40"})
check("the FILLED ticket places NOTHING (the time has passed)", not PLACED,
      str(len(PLACED)))
check("the fill ticket still recorded its fill (the D274 reconciler)",
      bool(st.get("fill_tickets")), str(st.get("fill_tickets")))

# (2) the UN-filled ticket: still order evidence (the fill-or-nothing entry)
st2 = run({"underlying": "DRAM", "strikes": [41.5], "qty": 5, "expiry": "2026-12-11",
           "fill_price": 0.41, "credit": None, "filled": False,
           "message_on_image": "BUY TO OPEN 5 DRAM 41.500 C 12/09/26 "
                               "LIMIT at 0.41 DAY"})
check("the UN-filled 'TO OPEN' ticket still enters", len(PLACED) == 1,
      str(len(PLACED)))

# (3) the painted 'FILLED' text is the belt when the flag is absent
st3 = run({"underlying": "DRAM", "strikes": [41.5], "qty": 5, "expiry": "2026-12-11",
           "fill_price": 0.4,
           "message_on_image": "BUY TO OPEN 5 DRAM 41.5C FILLED with 5 "
                               "filled at average 0.40"})
check("the painted FILLED text also suppresses the entry", not PLACED,
      str(len(PLACED)))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)