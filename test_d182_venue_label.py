"""test_d182_venue_label.py — the card's venue must match the executor (D182).

The re-place push for msg 4739R (a Tradier UNG single) labeled itself
[TIGER-PENDING]: trade_card_text's legacy map assumed option singles were
Tiger (they were — until the PDD/IWM/UNG orders routed to Tradier). A
mislabeled venue in the card misleads the audit trail we just spent the
weekend building.

Run: python test_d182_venue_label.py   (exit 0 = green)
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


def _card(**kw):
    base = {"instrument": "UNG 10C 12-02", "symbol": "UNG", "direction": "long",
            "entry": 0.25, "stop": 0.15, "targets": [0.45], "qty": 1,
            "horizon": "swing", "confidence": 60, "rationale": "x",
            "status": "pending", "executor": "tradier", "fill_note": None}
    base.update(kw)
    return base


check("D182: a Tradier pending labels OPT-TRADIER-PENDING (not TIGER)",
      "OPT-TRADIER-PENDING" in jp.trade_card_text(_card())
      and "TIGER" not in jp.trade_card_text(_card()),
      jp.trade_card_text(_card()).splitlines()[0])

check("D182: an open_tradier labels OPT-TRADIER (not SIM)",
      "[OPT-TRADIER]" in jp.trade_card_text(_card(status="open_tradier")),
      jp.trade_card_text(_card(status="open_tradier")).splitlines()[0])

check("D182: a closing Tradier labels OPT-TRADIER-CLOSING",
      "OPT-TRADIER-CLOSING" in jp.trade_card_text(_card(status="close_pending")),
      jp.trade_card_text(_card(status="close_pending")).splitlines()[0])

check("D182: the legacy Tiger labels are unchanged (no regression)",
      "TIGER-PENDING" in jp.trade_card_text(_card(executor="opt"))
      and "[TIGER]" in jp.trade_card_text(_card(executor="opt",
                                                 status="open_tiger")),
      jp.trade_card_text(_card(executor="opt")).splitlines()[0])

check("D182: non-option lanes keep their labels",
      "[BLACKBULL]" in jp.trade_card_text(_card(executor="bb",
                                                 status="open_bb",
                                                 symbol="US100")),
      jp.trade_card_text(_card(executor="bb", status="open_bb",
                               symbol="US100")).splitlines()[0])

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
