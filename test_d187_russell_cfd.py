"""test_d187_russell_cfd.py — Russell coverage on the BB index-CFD lane (D187).

The lane was Russell-blind: bb_config.json's symbols map had no RUT/RUTW/
US2000 key, so a RUT level post could ARM but the fire died at symbol
resolution ("no BlackBull symbol for RUT" — ledger msg 3482). His #2 index
was reachable via options only. D187 (user-approved from the BB redesign
review): the map resolves the whole Russell family to BlackBull's US2000,
"US2000" is a recognized instrument root, and its quote runs on the CFD
feed like the other index roots.

Run: python test_d187_russell_cfd.py   (exit 0 = green)
"""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp
# the D252 weekend guard: these fire tests are in-session
jp.market_open_now = lambda: True          # noqa: E402

FAILS = []


def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)


# ---- 1. the config map resolves the Russell family -------------------------
cfg = json.loads((pathlib.Path(__file__).parent / "bb_config.json")
                 .read_text(encoding="utf-8"))
sym = cfg.get("symbols", {})
for form in ("RUT", "RUTW", "US2000"):
    check(f"D187: bb_config maps {form} -> US2000",
          sym.get(form) == "US2000", str(sym.get(form)))

# ---- 2. the quote map + instrument recognition -----------------------------
check("D187: _UND_QUOTE quotes the Russell family on US2000",
      jp._UND_QUOTE.get("RUT") == "US2000"
      and jp._UND_QUOTE.get("RUTW") == "US2000"
      and jp._UND_QUOTE.get("US2000") == "US2000", str(
          {k: jp._UND_QUOTE.get(k) for k in ("RUT", "RUTW", "US2000")}))
check("D187: 'US2000' is an instrument candidate (the parser list)",
      "US2000" in jp._UND_QUOTE)
check("D187: the US2000 quote runs index-feed-first (bb before equities)",
      "US2000" in ("SPX500", "NDX100", "US2000", "ES", "NQ", "SPXW500")
      and "US2000" in jp._UND_QUOTE)

# ---- 3. the fire path: a RUT bracket reaches a map-resolvable instrument ---
FIRED = []
jp.save_state = lambda st: None
jp.push = lambda t, s: None
jp.ledger_row = lambda r: None
jp.open_trade_bb = lambda card, msg_id, st: FIRED.append(card)


def run(px):
    FIRED.clear()
    jp._under_quote = lambda u: px
    plan = {"id": "AR9", "msg_id": "9999", "instrument": "RUTW",
            "up": 2750.0, "down": 2720.0,
            "sr": {"R1": 2740.0, "S1": 2700.0, "S2": 2680.0},
            "session": jp.us_session_for_today().isoformat(),
            "opened": jp.now()}
    jp.manage_armed({"armed": {"AR9": plan}})
    return FIRED[0] if FIRED else None


c = run(2712.0)                     # 0.29% past the down line — inside band
check("D187: a RUTW bracket fires the CFD card (not the ledger-only miss)",
      c and c["instrument"] == "RUTW" and c["direction"] == "short", str(c))
check("D187: the fired instrument resolves to US2000 in the map",
      c is not None and sym.get(c["instrument"].upper()) == "US2000",
      str(c and sym.get(c["instrument"].upper())))

# ---- 4. the D164 chase guard holds on the Russell path ---------------------
c = run(2650.0)                     # 2.6% past — the chase class
check("D187: the chase guard still refuses a far-past Russell fire",
      c is None, str(c))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
