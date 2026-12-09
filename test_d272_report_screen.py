"""test_d272_report_screen.py — a P/L report is a STATUS, never an entry
(2026-12-10, msg 5039 "Nearly 4.5K in each Prop account, we made 2k last
night an more with ES Long today after Reverse Buy").

The message rode the "Reverse Buy" REFERENCE phrase (the setup's name) into
the entry gate and died as 'entry signal but no instrument' — while it is
pure bookkeeping. D272 = the profit-side twin of the D193 loss-report
guard: the subject+past result statements ('we made $N', '$N P/L', '$N in
each Prop account') never trade (the prop-firm class is score-only per the
user); the imperative exits ('book gains') and real entries are untouched.

Run: python test_d272_report_screen.py   (exit 0 = green)
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp                     # noqa: E402

FAILS = []


def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)


REPORT = ("Nearly 4.5K in each Prop account, we made 2k last night an more "
          "with ES Long today after Reverse Buy")

# ---- the predicate -------------------------------------------------
check("the 5039 prop-account report reads as a report",
      jp.is_profit_report(REPORT) is True)
check("'we made $N' is a report",
      jp.is_profit_report("we made 2k last night") is True)
check("the P/L shape is a report",
      jp.is_profit_report("Account Info — Total P/L 4452.00") is True)
check("the balance-in-account shape is a report",
      jp.is_profit_report("Nearly 4.5K in each Prop account") is True)
check("the loss twin is a report too",
      jp.is_profit_report("we lost 350 on the 7335/7350") is True)
check("'made gains' without a subject is a report (the 52/55 class)",
      jp.is_profit_report("52/55 made gains") is True)
check("future-gain talk is NOT a report ('should make nice gains')",
      jp.is_profit_report("All Bull Puts should make nice gains") is False)

# the imperative commands must NEVER match (they are exits/entries)
for txt in ("Take gains, 35% again",
            "Booking gains on 80% n holding 20%",
            "Pl book gains on all SPX Bull Puts",
            "1st target done✅\n\n-MK",
            "buy MSTR 68C at 3.3 for 12/11",
            "Sell SPX 7240P n Buy 7230P n collect $475 for today"):
    check(f"not a report: {txt[:34]!r}", jp.is_profit_report(txt) is False)

# ---- end-to-end: the report never reaches the entry gate ------------
jp.save_state = lambda st: None
jp.push = lambda t, s: None
jp._under_quote = lambda u: 7280.0
jp.bbc = lambda: type("B", (), {"get_quote": staticmethod(lambda i: 7280.0)})()
jp.spread_credit_mid = lambda u, e, l: None
jp.hermes_parse = lambda t, photo=None: {
    "instrument": None, "direction": "long", "action": "entry", "entry": None,
    "stop": None, "targets": [], "confidence": 50, "horizon": "",
    "rationale": "", "trim": None, "spread": None, "option": None}
EVENTS = []
jp.ledger_row = lambda r: EVENTS.append((r.get("event"), r.get("reason") or ""))


def _st():
    return {"seen_msg": {}, "open": {}, "closed": {}, "alerts_today": 0}


EVENTS.clear()
jp.process_message(REPORT, "5039", 0, None, _st())
evs = [e for e, _r in EVENTS]
check("the report does NOT die as INVALID", "INVALID" not in evs, str(evs))
check("the report records a terminal row", bool(evs), str(evs))
check("no ORDER/PENDING on a P/L report",
      not ({"ORDER", "PENDING"} & set(evs)), str(evs))

# ---- the exit side is untouched -----------------------------------
EXITS = []
jp.handle_exit_update = lambda act, norm, mid, st, text: EXITS.append(mid)
EVENTS.clear()
jp.process_message("we made 100% on the calls, book the rest", "9001", 0,
                   None, _st())
check("the report + exit command still EXITS", EXITS == ["9001"], str(EXITS))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)