"""test_d236_trade_card.py — the canonical card (the trading-as-a-service).

User 2026-12-04: every format translates to the canonical
'Sell X n Buy Y n collect $N for <date>'; the missing fields are BLANK
and fill from the external sources (the tickets, the tape, the flow);
complete -> trade; still missing -> park with the reason.

Run: python test_d236_trade_card.py   (exit 0 = green)
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import trade_card as tc             # noqa: E402

FAILS = []
def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)

norm = {"msg_id": "4845",
        "spread": {"legs": [{"strike": 7410, "right": "call", "action": "sell"},
                            {"strike": 7430, "right": "call", "action": "buy"}],
                   "net": 8.8},
        "entry": 8.8, "expiry": "2026-12-02", "qty": 3}
c = tc.build_card(norm, "Sell SPX 7410C n Buy 7430C n collect $880 to $890 for today")
check("D236: the complete card reads the canonical form",
      "Sell 7410C" in tc.card_text(c) and "Buy 7430C" in tc.card_text(c)
      and "8.8" in tc.card_text(c) and "2026-12-02" in tc.card_text(c),
      tc.card_text(c))
check("D236: the complete card is COMPLETE",
      c["status"] == "COMPLETE" and not c["missing"], str(c["status"]))

norm2 = {"msg_id": "4863",
         "spread": {"legs": [{"strike": 7410, "right": "call", "action": "sell"},
                             {"strike": 7425, "right": "call", "action": "buy"}],
                    "net": 3.95},
         "entry": 3.95, "expiry": None}
c2 = tc.build_card(norm2, "Sell 7410C n Buy 7425C n collect around $390 to $395")
check("D236: the missing expiry is BLANK and named",
      c2["status"] == "INCOMPLETE" and "expiry" in c2["missing"],
      tc.card_text(c2))
check("D236: the blanks carry the TD provenance",
      c2["expiry_src"] == "TD" and c2["flow"] == "TD")

c3 = tc.build_card(norm2, "x", status="PARKED", reason="expiry not stated (D206)")
check("D236: the parked card names the reason",
      c3["status"] == "PARKED" and "D206" in c3["reason"], tc.card_text(c3))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
