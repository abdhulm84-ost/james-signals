"""test_d180_pred_phrase.py — predictive gain-talk is not an entry (D180).

msg 4698 (2026-11-26): 'Nice drop on spx, we can make nice gains on 40/60
bear calls this evening' rode the brain's entry label to the order door —
D168 caught only the time-deferral form, and the equity-scale gate was
skipped because the text named the ticker ('spx'), so 40/60 aimed at SPXW
and only the Thanksgiving reject stopped it. Two gates now: (a) predictive
future-gain-talk that NAMES strikes and commands nothing classifies as
narrative (the 3284 card contract is exempt), and (b) equity-scale strikes
under an INDEX root park regardless of a ticker mention. A 3284 card with
NO visible date still reaches the door — and parks at the D206 date gate
(never a guessed next-Friday contract).

Run: python test_d180_pred_phrase.py   (exit 0 = green)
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


# ---- 1. the predicate -----------------------------------------------------
check("D180: the 4698 message IS a predictive entry (blocked)",
      jp.predictive_entry("Nice drop on spx, we can make nice gains on "
                          "40/60 bear calls this evening") is True)
check("D180: a real command is never blocked",
      jp.predictive_entry("we can make nice gains, sell SPX 7240C n Buy "
                          "7260C n collect $900 for today") is False)
check("D180: the AMKR strike+premium bracket keeps trading",
      jp.predictive_entry("AMKR 38C at 1.8 will double") is False)
check("D180: pure commentary (the 3284 card contract) is never blocked",
      jp.predictive_entry("market looks heavy here") is False
      and jp.predictive_entry("we should make gains with bot") is False)
check("D180: a level prediction without strikes is not this class",
      jp.predictive_entry("we will see a big drop today") is False)
check("D180: past-tense gain talk is not a future entry",
      jp.predictive_entry("we made nice gains on the bear calls") is False)

# ---- 2. the door: the 4698 message never reaches the venue ----------------
PLACED, PUSHES, ROWS = [], [], []
jp.save_state = lambda st: None
jp.push = lambda t, s: PUSHES.append(t)
jp.ledger_row = lambda r: ROWS.append(r)
# stub the park (its CSV dedupe swallows re-runs and the live register must
# not collect fixture rows) — record the row ourselves so the assertions hold
jp.park_signal = lambda norm, mid, text, why: ROWS.append(
    {"event": "PARKED", "msg_id": mid, "reason": why})
jp._load_book = lambda: jp.Book()
jp._save_book = lambda b: None
jp._under_quote = lambda u: 7242.0
jp.spread_credit_mid = lambda *a, **k: 9.0
jp._tradier_close_status = lambda oid: ("filled", 9.0)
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

st = {"seen_msg": {}, "open": {}, "closed": {}, "alerts_today": 0,
      "shadow": {}}
jp.open_multileg_tradier(
    {"instrument": "SPXW", "direction": "short", "entry": 9.0,
     "spread": {"type": "credit", "legs": [
         {"action": "sell", "strike": 40.0, "right": "call"},
         {"action": "buy", "strike": 60.0, "right": "call"}]}},
    "Nice drop on spx, we can make nice gains on 40/60 bear calls this evening",
    "4698", st)
check("D180: the exact 4698 message never reaches the venue (D168 belt)",
      not PLACED and any(r.get("event") in ("PLAN", "PREDICTIVE")
                         for r in ROWS),
      str((len(PLACED), [r.get("event") for r in ROWS])))

# the same class WITHOUT the time-deferral isolates the D180 gate
PLACED.clear(); PUSHES.clear(); ROWS.clear()
jp.open_multileg_tradier(
    {"instrument": "SPXW", "direction": "short", "entry": 9.0,
     "spread": {"type": "credit", "legs": [
         {"action": "sell", "strike": 40.0, "right": "call"},
         {"action": "buy", "strike": 60.0, "right": "call"}]}},
    "Nice drop on spx, we can make nice gains on 40/60 bear calls", "4698b",
    st)
check("D180: predictive gain-talk naming strikes blocks without a deferral",
      not PLACED and any(r.get("event") == "PREDICTIVE" for r in ROWS),
      str((len(PLACED), [r.get("event") for r in ROWS])))

# ---- 3. the belt: a COMMAND with unrepairable index-scale garbage parks --
# (2-digit strikes are the documented lotto anchor: 40 -> 7240; 3-digit
# beside 3-digit is neither anchored nor droppable-digit-repaired)
PLACED.clear(); PUSHES.clear(); ROWS.clear()
jp.open_multileg_tradier(
    {"instrument": "SPXW", "direction": "short", "entry": 0.8,
     "spread": {"type": "credit", "legs": [
         {"action": "sell", "strike": 500.0, "right": "call"},
         {"action": "buy", "strike": 550.0, "right": "call"}]}},
    "Sell SPX 500C n Buy 550C n collect $80 for today", "4699", st)
check("D180: a command cannot save unrepairable equity-scale index strikes",
      not PLACED and any(r.get("event") == "PARKED" for r in ROWS),
      str((len(PLACED), [r.get("event") for r in ROWS])))

# ---- 4. the 3284 card contract meets the D206 date gate -------------------
# D206 doctrine: the commentary+card contract still REACHES the door (the
# D180 predictive gate must not eat it) but with no visible date the entry
# PARKS — never a guessed next-Friday contract. The session reads shut so
# the D221 in-session context cannot date it instead.
jp.market_open_now = lambda: False
PLACED.clear(); PUSHES.clear(); ROWS.clear()
jp.open_multileg_tradier(
    {"instrument": "SPXW", "direction": "short", "entry": 6.8,
     "spread": {"type": "credit", "legs": [
         {"action": "sell", "strike": 7640.0, "right": "put"},
         {"action": "buy", "strike": 7630.0, "right": "put"}],
         "_unverified": True}},
    "market looks heavy here", "3284", st)
check("D206: date-less card parks, never a guessed contract",
      not PLACED and any(r.get("event") == "EXPIRY_GUESS" for r in ROWS),
      str((len(PLACED), [(r.get("event"), r.get("reason")) for r in ROWS[-1:]])))
check("D180: the park is the DATE gate, not the predictive gate",
      not any(r.get("event") == "PREDICTIVE" for r in ROWS),
      str([r.get("event") for r in ROWS]))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
