"""test_b2_advisory.py — the B2 advisory lane: the gap-filler that never
orders (2026-11-30).

B2 fills the gaps the audit found: the expiry conflicts (the text vs the
image date), the shorthand pairs ("20/40"), the bare status claims ("80%"),
and the portfolio snapshots (his book rows with no signal). Each fires an
advisory + a scoreable row; the score = "how many going in the right
direction". READ-ONLY: the lane never orders, and a B2 failure can never
touch the main flow (the hook is try/except'd).

Run: python test_b2_advisory.py   (exit 0 = green)
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import b2_advisory as b2           # noqa: E402
import james_pipe as jp            # noqa: E402

FAILS = []


def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)


b2.CSV = pathlib.Path("_t_b2_advisory.csv")
if b2.CSV.exists():
    b2.CSV.unlink()


def hit(text, norm):
    for det in b2.DETECTORS:
        r = det(text, norm)
        if r:
            return r
    return None


# ---- (a) the expiry conflict ---------------------------------------------
r = hit("buy SPY 726P at 5 for 11/27", {"expiry": "2026-12-04"})
check("B2a: the text date vs the image date fires the expiry conflict",
      r and r[0] == "expiry-conflict" and "11-27" in r[1], str(r))
r = hit("buy SPY 726P at 5 for 11/27", {"expiry": "2026-11-27"})
check("B2a: matching dates stay silent", r is None, str(r))

# ---- (b) the shorthand pair ----------------------------------------------
r = hit("Pl book gains on 20/40 bear calls", {"img_strikes": [7320.0, 7340.0]})
check("B2b: '20/40' resolves to the shot's 7320/7340 (the last-two-digits)",
      r and r[0] == "shorthand-pair" and "7320/7340" in r[2], str(r))
check("B2b: an M/D date never fires the shorthand",
      hit("buy UNG 10C at 0.25 for 12/02", {}) is None
      and hit("buy UNG 10C at 0.25 for 12/2", {}) is None)
r = hit("book gains on 99/98 calls", {"img_strikes": [7320.0, 7340.0]})
check("B2b: an unmatched pair stays unresolved (never guesses)",
      r and r[2] == "unresolved", str(r))

# ---- (c) the bare status claim -------------------------------------------
r = hit("80%", {"message_on_image": "shot"})
check("B2c: a bare claim with no command fires the claim-status",
      r and r[0] == "claim-status" and "+80%" in r[2], str(r))
check("B2c: a real command is not a status",
      hit("trim 80% on rut bear calls", {}) is None)
# ---- D211: the qualitative + mixed claim capture --------------------------
check("B2c: the qualitative claim fires (the capture gap: no %/no $)",
      hit("SPX below 7329, Nice drop on it", {}) is not None
      and hit("SPX below 7329, Nice drop on it", {})[0] == "claim-status",
      str(hit("SPX below 7329, Nice drop on it", {})))
check("B2c: the claim FORM records beside a command (the mixed class)",
      hit("100% on IWM Puts, Pl book gains", {}) is not None,
      str(hit("100% on IWM Puts, Pl book gains", {})))
check("B2c: the SIZE form beside a command stays silent ('trim 80%')",
      hit("trim 80% on rut bear calls", {}) is None)
check("B2c: the counterfactual ('would have made gains') is not a claim",
      hit("otherwise we would have made lot more gains", {}) is None)
check("B2c: a discount % is not a claim (D189 — msg 4765 promo)",
      hit("40% discount, use Promo code NOFEE40", {}) is None
      and hit("40% off with code SAVE40", {}) is None)

# ---- (d) the portfolio snapshot ------------------------------------------
r = hit("", {"message_on_image": "portfolio row SPXW 7280 / 7315 Calls exp "
                                 "2026-11-27 pnl 201.0"})
check("B2d: his book row fires the snapshot advisory (GREEN)",
      r and r[0] == "snapshot" and "GREEN" in r[1] and "7280" in r[1], str(r))
r = hit("", {"message_on_image": "portfolio row RUTW 2725 / 2740 Calls exp "
                                 "2026-11-27 pnl -1392.0"})
check("B2d: a red row flags RED", r and "RED" in r[1], str(r))

# ---- the write, the dedupe, and the no-interference -----------------------
st = {"seen_msg": {}, "open": {}, "closed": {}, "alerts_today": 0}
rows = b2.advise("80%", {"message_on_image": "shot"}, "9830", st)
check("B2: advise() writes the scoreable row (score pending)",
      len(rows) == 1 and rows[0]["score"] == "pending", str(rows))
rows2 = b2.advise("80%", {"message_on_image": "shot"}, "9830", st)
check("B2: the gap-check replays never double (the dedupe)",
      rows2 == [], str(rows2))

# the hook isolation: a B2 failure can never touch the flow
_orig = b2.advise
b2.advise = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom"))
jp.save_state = lambda st: None
jp.push = lambda t, s: None
jp.ledger_row = lambda r: None
jp.park_signal = lambda c, m, t, w: None
jp._listed = lambda *a: (True, False, None)
jp.spread_credit_mid = lambda u, e, l: None
jp._under_quote = lambda u: 7639.6
ROWSX = []
jp.ledger_row = lambda r: ROWSX.append(r)
jp.hermes_parse = lambda t, photo=None: {
    "instrument": "SPX500", "direction": "short", "action": "entry",
    "entry": None, "stop": None, "targets": [], "confidence": 50,
    "horizon": "", "rationale": "x", "trim": None,
    "spread": None, "option": None}
try:
    jp.process_message("80% on all of them", "9831", 0, None,
                       {"seen_msg": {}, "open": {}, "closed": {},
                        "alerts_today": 0})
    check("B2: a B2 crash never touches the flow (the message still handled)",
          True)
except Exception as e:
    check("B2: a B2 crash never touches the flow (the message still handled)",
          False, str(e))
b2.advise = _orig

# ---- D192: the post-merge re-fire writes image-derived advisories ----------
b2.CSV.unlink(missing_ok=True)
jp._advisory_refire({"message_on_image": "portfolio row SPXW 7325 / 7335 Calls exp "
                                         "2026-11-30 pnl 675.0",
                     "img_strikes": [7325.0, 7335.0], "instrument": "SPXW"},
                    "", "9870", {"seen_msg": {}, "open": {}, "closed": {},
                                 "alerts_today": 0})
import csv as _csv
_rows = list(_csv.DictReader(b2.CSV.open(encoding="utf-8")))
check("B2: the post-merge re-fire writes the snapshot advisory (D192)",
      any(r["kind"] == "snapshot" and r["msg_id"] == "9870" for r in _rows),
      str(_rows))

b2.CSV.unlink(missing_ok=True)
print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
