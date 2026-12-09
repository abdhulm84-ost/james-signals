"""test_d188_image_gate.py — the photo itself is the image flag (D188).

Incident (2026-11-30, msg 4762 -> TL4762): a BARE position screenshot ("Your
position, qty -15, average credit $5.85") opened a trade at the multileg
door. D161's gate reads the MERGED image fields — which land LATE (the
enrich thread logged "image fields ->" 99s AFTER the entry had already
placed). The photo's EXISTENCE is known synchronously; the gate must see it.
13 min later the same class hit msg 4766 and D161 fired correctly — this is
a timing race, not a logic hole. Rule: message has media ⇒ image rules,
regardless of merge timing.

Run: python test_d188_image_gate.py   (exit 0 = green)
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


# ---- 1. the synchronous flag propagates card -> norm -----------------------
try:
    _ok, _why, _norm = jp.validate_card(
        {"instrument": "SPXW", "direction": "short", "action": "entry",
         "entry": 5.85,
         "spread": {"type": "credit", "legs": [
             {"action": "sell", "strike": 7325.0, "right": "call"},
             {"action": "buy", "strike": 7335.0, "right": "call"}]},
         "_has_photo": True}, "")
    check("D188: the _has_photo flag propagates into the norm",
          bool(_norm.get("_has_photo")), f"{_ok} {_why} {_norm.get('_has_photo')}")
except Exception as e:
    check("D188: the _has_photo flag propagates into the norm", False, str(e))

# ---- 2. the multileg order door -------------------------------------------
PLACED, PUSHES, LEDGER = [], [], []
jp.save_state = lambda st: None
jp.push = lambda t, s: PUSHES.append(t)
jp.ledger_row = lambda r: LEDGER.append(r)
jp._load_book = lambda: jp.Book()
jp._save_book = lambda b: None
jp._under_quote = lambda u: (7242.0 if str(u).upper().startswith("SPX")
                             else 638.0)
jp.spread_credit_mid = lambda *a, **k: 5.85
jp._tradier_close_status = lambda oid: ("filled", 5.85)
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
# D40 clock-pin family: the session reads OPEN — the 'for today' ticket case
# models an in-session arrival (D238 parks the 0DTE only after the bell).
jp.market_open_now = lambda: True

STATUS_IMG = ("Your position Quantity -15 Average credit $5.85 "
              "Current price $5.70 Market value -$8,550")
CARD_LEGS = {"type": "credit", "legs": [
    {"action": "sell", "strike": 7325.0, "right": "call"},
    {"action": "buy", "strike": 7335.0, "right": "call"}]}

# the 4762 reproduction: bare photo (fields NOT yet merged), no text
st = {"seen_msg": {}, "open": {}, "closed": {}, "alerts_today": 0, "shadow": {}}
jp.open_multileg_tradier(
    {"instrument": "SPXW", "direction": "short", "entry": 5.85,
     "spread": dict(CARD_LEGS), "_has_photo": True}, "", "9920", st)
check("D188: a bare photo (late fields) -> NO order at the multileg door",
      not PLACED, str((len(PLACED), PUSHES[:1])))
check("D188: it is recorded as STATUS (D161-style terminal row)",
      any(r.get("event") == "STATUS" and "D161" in str(r.get("reason"))
          for r in LEDGER), str(LEDGER[-1:]))

# regression: photo WITH entry text still places (his ticket shots)
PLACED.clear(); PUSHES.clear(); LEDGER.clear()
jp.open_multileg_tradier(
    {"instrument": "SPXW", "direction": "short", "entry": 5.85,
     "spread": dict(CARD_LEGS), "_has_photo": True},
    "Sell SPX 7325C n Buy 7335C n collect $575 to $580 for today", "9921",
    {"seen_msg": {}, "open": {}, "closed": {}, "alerts_today": 0, "shadow": {}})
check("D188: photo + real entry text still places (no over-blocking)",
      len(PLACED) == 1, str((len(PLACED), PUSHES[:1])))

# the 3284 contract — image-LESS card-only spread: D188 must not image-gate
# it (no photo ⇒ never a STATUS row). D206 doctrine: with NO visible date
# the entry PARKS at the DATE gate — never a guessed next-Friday contract.
# The session reads shut here so the D221 in-session context cannot date it.
jp.market_open_now = lambda: False
PLACED.clear(); PUSHES.clear(); LEDGER.clear()
jp.open_multileg_tradier(
    {"instrument": "SPXW", "direction": "short", "entry": 6.8,
     "spread": {"type": "credit", "legs": [
         {"action": "sell", "strike": 7640.0, "right": "put"},
         {"action": "buy", "strike": 7630.0, "right": "put"}],
         "_unverified": True}},
    "market looks heavy here", "9922",
    {"seen_msg": {}, "open": {}, "closed": {}, "alerts_today": 0, "shadow": {}})
check("D206: date-less card parks, never a guessed contract",
      not PLACED and any(r.get("event") == "EXPIRY_GUESS" for r in LEDGER),
      str((len(PLACED), [(r.get("event"), r.get("reason")) for r in LEDGER[-2:]])))
check("D188: the park is the DATE gate — the image gate never saw this card",
      not any(r.get("event") == "STATUS" for r in LEDGER),
      str([r.get("event") for r in LEDGER]))
jp.market_open_now = lambda: True

# ---- 3. the single-leg order door -----------------------------------------
def _bomb(*a, **k):
    raise AssertionError("tiger() must not be called without evidence")


jp.tiger = _bomb
LEDGER.clear()
jp.open_option_trade(
    {"instrument": "DLTR", "direction": "long", "entry": 4.1,
     "option": {"underlying": "DLTR", "strike": 152.5, "right": "call"},
     "_has_photo": True},
    "9923", {"seen_msg": {}, "open": {}, "closed": {}, "alerts_today": 0,
             "shadow": {}}, text=None)
check("D188: bare photo -> NO order at the single-leg door",
      any(r.get("event") == "STATUS" and "D161" in str(r.get("reason"))
          for r in LEDGER), str(LEDGER[-1:]))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
