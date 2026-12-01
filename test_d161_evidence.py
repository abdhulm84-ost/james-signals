"""test_d161_evidence.py — image-only status shots never open trades (D161).

Incident (2026-11-25, msg 4623 -> TL4623): a position screenshot ("Your
position: -12, Average credit $7.20") reached the order door as a card — the
vision legs + the shot's credit became a resting entry at 7.20, with the
expiry guessed 11/27 (the shot's date line was cut off). Cancelled by triage
before any fill. Rule: a message may only OPEN a trade with entry evidence —
text legs, a trade command (buy/sell/collect/enter), a strike+premium
bracket, or ticket wording ('TO OPEN') on the image. Status shots are
recorded, never ordered.

Run: python test_d161_evidence.py   (exit 0 = green)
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


# ---- 1. the evidence predicate --------------------------------------------
STATUS_IMG = "Your position: Quantity -12, Average credit $7.20, Current price $6.30"
check("D161: a position shot with no text has NO evidence",
      jp.entry_evidence("", {"message_on_image": STATUS_IMG}) is False)
check("D161: commentary + a status shot has NO evidence",
      jp.entry_evidence("Nice drop on spx",
                        {"message_on_image": STATUS_IMG}) is False)
check("D161: text legs are evidence",
      jp.entry_evidence("Selling QQQ 635C n 636C and collecting $170 and $110",
                        {}) is True)
check("D161: a trade command is evidence",
      jp.entry_evidence("buy GLW 130C at 5.4", {}) is True)
check("D161: a strike+premium bracket is evidence (AMKR rule)",
      jp.entry_evidence("AMKR 38C at 1.8", {}) is True)
check("D161: ticket wording on the image is evidence",
      jp.entry_evidence("", {"message_on_image":
                             "TO OPEN 10 7700C / BUY 10 7715C"}) is True)

# ---- 2. the multileg order door -------------------------------------------
PLACED, PUSHES, LEDGER = [], [], []
jp.save_state = lambda st: None
jp.push = lambda t, s: PUSHES.append(t)
jp.ledger_row = lambda r: LEDGER.append(r)
jp._load_book = lambda: jp.Book()
jp._save_book = lambda b: None
# D174: the spot guard band-checks the print against the strikes — give
# SPX roots an SPX-scale spot (638 was a QQQ leftover and now parks).
jp._under_quote = lambda u: (7242.0 if str(u).upper().startswith("SPX")
                             else 638.0)
jp.spread_credit_mid = lambda *a, **k: 4.3
jp._tradier_close_status = lambda oid: ("filled", 4.3)
jp.time.sleep = lambda s: None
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
        return je.ExecResult(ok=True, venue="tradier", order_id="T1",
                             reason="stub")


jp._TRADIER = lambda: _FakeTradier()

st = {"seen_msg": {}, "open": {}, "closed": {}, "alerts_today": 0, "shadow": {}}
jp.open_multileg_tradier(
    {"instrument": "SPXW", "direction": "short", "entry": 7.2,
     "spread": {"type": "credit", "legs": [
         {"action": "sell", "strike": 7205.0, "right": "call"},
         {"action": "buy", "strike": 7225.0, "right": "call"}]},
     "message_on_image": STATUS_IMG},
    "", "9901", st)
check("D161: image-only status shot -> NO order at the multileg door",
      not PLACED, str((len(PLACED), PUSHES[:1])))
check("D161: it is recorded as STATUS (the D157 terminal row exists)",
      any(r.get("event") == "STATUS" and "D161" in str(r.get("reason"))
          for r in LEDGER), str(LEDGER[-1:]))

# regression: a real text entry still places
PLACED.clear(); PUSHES.clear(); LEDGER.clear()
jp.open_multileg_tradier(
    {"instrument": "SPX", "direction": "short", "entry": 2.7,
     "spread": {"type": "credit", "legs": [
         {"action": "sell", "strike": 7185.0, "right": "call"},
         {"action": "buy", "strike": 7200.0, "right": "call"}]}},
    "Sell SPX 7185C n Buy 7200C n collect $270 to $290 for today", "9902",
    {"seen_msg": {}, "open": {}, "closed": {}, "alerts_today": 0, "shadow": {}})
check("D161: a real text entry still places (no over-blocking)",
      len(PLACED) == 1, str((len(PLACED), PUSHES[:1])))

# regression: the 3284 contract — a card-only spread with NO image keeps its
# trusted-geometry path (narrative text + coherent brain card)
PLACED.clear(); PUSHES.clear(); LEDGER.clear()
jp.open_multileg_tradier(
    {"instrument": "SPXW", "direction": "short", "entry": 6.8,
     "expiry": "2026-12-04",
     "spread": {"type": "credit", "legs": [
         {"action": "sell", "strike": 7640.0, "right": "put"},
         {"action": "buy", "strike": 7630.0, "right": "put"}],
         "_unverified": True}},
    "market looks heavy here", "9904",
    {"seen_msg": {}, "open": {}, "closed": {}, "alerts_today": 0, "shadow": {}})
check("D161: image-less card-only spread still places (3284 contract)",
      len(PLACED) == 1, str((len(PLACED), LEDGER[-2:])))

# ---- 3. the single-leg order door -----------------------------------------
def _bomb(*a, **k):
    raise AssertionError("tiger() must not be called without evidence")


jp.tiger = _bomb
LEDGER.clear()
jp.open_option_trade(
    {"instrument": "DLTR", "direction": "long", "entry": 4.1,
     "option": {"underlying": "DLTR", "strike": 152.5, "right": "call"},
     "message_on_image": STATUS_IMG},
    "9903", {"seen_msg": {}, "open": {}, "closed": {}, "alerts_today": 0,
             "shadow": {}}, text=None)
check("D161: image-only status shot -> NO order at the single-leg door",
      any(r.get("event") == "STATUS" and "D161" in str(r.get("reason"))
          for r in LEDGER), str(LEDGER[-1:]))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
