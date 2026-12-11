# -*- coding: utf-8 -*-
"""restate_1211.py — book-vs-broker restate of the D290-era rows (2026-12-11).

The venue's fill records are the truth (the user's rule: book == broker).
This script rewrites the seven damaged rows to the venue's actual cash flows
and expiry settlements, and appends a ledger RESTATE row per correction.

Venue-truth values (computed from paper-api.alpaca.markets order fills +
official closes SPX 12-08 7257.08 / 12-10 7046.57):

  TL4973  12-08  round-trip 7265C (buy 7.10, sell 4.70)        -240
  TL4991  12-08  naked short 7220C settled ITM 37.08            -378
          (cash +3330: sell 7220C 15.20, buy 7235C 6.10,
           sell 7235C 24.20; buy-back expired unfilled)
  TL5005  12-08  sell 7240P 14.00 / buy 7215P 4.50 / close      +900
          buy 7240P 0.50; long 7215P expired OTM at 7257.08
  TL5011  12-08  buy 7265C x3 @2.50 (sell-7250C NEVER placed);  -1934
          the close bought 7250C x2 @13.00 vs a phantom short;
          7250C settled 7.08 at 7257.08. venue qty 3 (book 2)
  TL5090  12-10  entry = buy 7220C @8.00 ONLY (sell-7200C never  -715
          placed); TPO+close churned 7200C/7220C legs; all OTM
          at 7046.57. Book phantom: +800
  TL5115  12-10  3 of 4 legs filled (short 7075C expired         -495
          unfilled); net credit 5.05 (14.40-1.35-8.00);
          settled -10.00 intrinsic at 7046.57. Booked -865
          (entry read as the wing's 1.35)
  TL5101  12-18  90P wing EXPIRED UNFILLED -> venue holds a     (open)
          NAKED short 3x SNDK 95P @6.70 (mark ~12.2, unreal
          ~-1650). Book phantom: defined-risk +510

Run AFTER the code fixes, with the pipes killed (D115):
    powershell -File kill_all_pipes.ps1
    python restate_1211.py
    (restart via james_signals.vbs)
"""
import json
import pathlib
import sys
import time

P = pathlib.Path(__file__).parent / "state.json"
LEDGER = pathlib.Path(__file__).parent / "ledger.csv"

CORRECTIONS = {
    "TL4973": dict(
        status="closed", exit_price=4.7, pnl=-240.0, entry=7.1, qty=1,
        note=("D290 restate: venue truth = round-trip 7265C only "
              "(buy 7.10 x1, sell 4.70 x1 = -240). The sell-7250C entry leg "
              "was NEVER placed; the close buy-7250C canceled."),
    ),
    "TL4991": dict(
        status="closed", exit_price=7257.08, pnl=-378.0, entry=9.1, qty=1,
        note=("D290 restate: venue truth = short 7220C + long 7235C opened "
              "(credit 9.10), the wing closed mid-session at 24.20, the "
              "short-7220C buy-back EXPIRED UNFILLED -> naked short 7220C "
              "settled ITM 37.08 at SPX 7257.08. Cash +3330 - 3708 = -378."),
    ),
    "TL5005": dict(
        status="closed", exit_price=7257.08, pnl=900.0, entry=9.5, qty=1,
        note=("D290 restate: venue truth = sell 7240P @14.00 + buy 7215P "
              "@4.50 (credit 9.50), close bought the 7240P at 0.50; the "
              "close's sell-7215P EXPIRED UNFILLED (long put rode OTM at "
              "7257.08). Cash +1400-450-50 = +900."),
    ),
    "TL5011": dict(
        status="closed", exit_price=7257.08, pnl=-1934.0, entry=2.5, qty=3,
        note=("D290 restate: venue truth = buy 7265C x3 @2.50 ONLY (the "
              "sell-7250C entry leg was NEVER placed; venue qty 3, book said "
              "2). The D248 close then BOUGHT 7250C x2 @13.00 against a "
              "phantom short (real cash -2600) and its sell-7265C x2 expired "
              "unfilled. At SPX 7257.08: 7250C x2 settle +7.08 -> -3350 + "
              "1416 = -1934."),
    ),
    "TL5090": dict(
        status="closed", exit_price=7046.57, pnl=-715.0, entry=8.0, qty=1,
        note=("D290 restate: the entry placed ONLY the buy-7220C @8.00 "
              "(sell-7200C leg NEVER placed at the venue) — the booked "
              "'credit 8.0 / +800' was a phantom package. TPO (buy 7200C "
              "6.40 / sell 7220C 7.30) and close (buy 7200C 0.10 / sell "
              "7220C 0.05) churned against legs that never existed. Venue "
              "cash -800-640+730-10+5 = -715; all expired OTM at 7046.57."),
    ),
    "TL5115": dict(
        status="closed", exit_price=7046.57, pnl=-495.0, entry=5.05, qty=1,
        legs=[[7075.0, "put", "sell"], [7085.0, "call", "buy"],
              [7065.0, "put", "buy"]],
        note=("D290 restate: 3 of 4 legs filled — the short 7075C EXPIRED "
              "UNFILLED (per-leg limit 8.00 on a ~2.50 leg). Real net credit "
              "5.05 (14.40-1.35-8.00), settled -10.00 intrinsic at 7046.57 "
              "-> -495 (booked -865 from the wing's 1.35 read as the entry; "
              "at his fill 8.00 the honest loss was -200)."),
    ),
    "TL5101": dict(
        legs=[[95.0, "put", "sell"]],
        note=("D290 restate: the 90P wing EXPIRED UNFILLED (id 1df4eea1) -> "
              "the venue holds a NAKED short 3x SNDK 95P 12/18 @6.70 (mark "
              "~12.2, unreal ~-1650). Defined-risk restore (buy 3x 90P) or "
              "flatten = the user's call at the Fri 09:30 ET open. GTC "
              "buy-back 5.36 rests (id 7d7345fa)."),
    ),
    # ---- the venue-truth guard's historical finds (2026-12-11, orphan class)
    "TL3813R": dict(status="closed", pnl=-5.0,
                    note="venue-truth restate: real fills booked 0 (orphan void)"),
    "TL3955R": dict(status="closed", pnl=-40.0,
                    note="venue-truth restate: real fills booked 0 (orphan void)"),
    "TL3956R": dict(status="closed", pnl=5.0,
                    note="venue-truth restate: real fills booked 0 (orphan void)"),
    "TL3964R": dict(status="closed", pnl=-360.0,
                    note="venue-truth restate: real fills booked 0 (orphan void)"),
    "TL4817R": dict(status="closed", pnl=710.0,
                    note="venue-truth restate: real fills booked 0 (orphan void)"),
    "TL4838": dict(status="closed", pnl=50.0,
                   note="venue-truth restate: real fills booked 0 (orphan void)"),
    "O1796654228": dict(
        status="closed", pnl=-2541.0,
        note=("venue-truth restate: the META 650C entry FILLED TWICE "
              "(12.15 + 15.60 = -2,775 cash; ids 9a9016ef + a55e697c) and "
              "settled ITM at 651.17 on 12-09 (+234) — the book voided the row at 0 as "
              "'entry unfilled, cancelled' (the D297 orphan class)")),
    "O1796740550": dict(
        status="open_tradier", pnl=None, qty=6, entry=1.3767,
        order_id="156d89b6-0756-4a11-8684-1fc733f5044c,"
                 "26a8a4ea-28d5-46fe-bf44-47f40a63328c,"
                 "35866285-497a-44ac-b2db-d0bc07b1541b",
        note=("venue-truth restate: the CMCSA 25.5C entry filled in 3 tranches "
              "(2+2+2 @ 1.36/1.37/1.40 = 6 live calls, cash -826) while the "
              "book voided the row at 0 ('judge SKIP — park'). The venue "
              "HOLDS the 6 lots into today's expiry — REOPENED so the "
              "manage/settle own them (the D300 add-merge class)")),
}


def main():
    st = json.loads(P.read_text(encoding="utf-8"))
    ts = time.strftime("%Y-%m-%d %H:%M:%S")
    ledger_adds = []
    for tid, c in CORRECTIONS.items():
        t = None
        for bucket in ("open", "closed"):
            v = (st.get(bucket) or {}).get(tid)
            if isinstance(v, dict):
                t, src_bucket = v, bucket
                break
        if t is None:
            print(f"MISS  {tid} — not in state.json")
            continue
        before = (t.get("pnl"), t.get("entry"), t.get("status"))
        for f in ("status", "exit_price", "pnl", "entry", "qty", "legs"):
            if f in c:
                t[f] = c[f]
        note = c.get("note", "")
        if note and note not in str(t.get("fill_note") or ""):
            t["fill_note"] = (t.get("fill_note") or "") + " | " + note
        # tidy the 30x TPO churn echo
        fn = str(t.get("fill_note") or "")
        if fn.count("TPO 5.36 (D266)") > 3:
            head, _, tail = fn.partition("TPO 5.36 (D266)")
            n = 1 + tail.count("TPO 5.36 (D266)")
            rest = tail.replace("TPO 5.36 (D266)", "")
            t["fill_note"] = head + f"TPO 5.36 (D266) x{n}" + rest
        # move between buckets both ways: settle -> closed, reopen -> open
        if c.get("status") == "closed" and src_bucket == "open":
            st["open"].pop(tid, None)
            st.setdefault("closed", {})[tid] = t
        elif c.get("status") == "open_tradier" and src_bucket == "closed":
            st.setdefault("closed", {}).pop(tid, None)
            st.setdefault("open", {})[tid] = t
        ledger_adds.append({**t, "event": "RESTATE", "ts": ts,
                            "reason": note[:240]})
        print(f"OK    {tid}: {before} -> pnl={t.get('pnl')} entry={t.get('entry')} "
              f"status={t.get('status')} qty={t.get('qty')}")

    tmp = P.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(st, indent=1), encoding="utf-8")
    tmp.replace(P)
    print(f"WROTE {P} (atomic)")

    if LEDGER.exists() and ledger_adds:
        import csv
        with LEDGER.open("a", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            for r in ledger_adds:
                w.writerow([
                    ts, "RESTATE", r.get("id", ""), r.get("msg_id", ""),
                    r.get("instrument", ""), r.get("symbol", ""),
                    r.get("direction", ""), r.get("entry", ""),
                    r.get("stop", ""), r.get("targets", ""), r.get("qty", ""),
                    r.get("order_id", ""), r.get("confidence", ""),
                    r.get("horizon", ""), r.get("status", ""),
                    r.get("reason", ""), "",
                ])
        print(f"APPENDED {len(ledger_adds)} RESTATE rows to {LEDGER}")
    print("RESTATE DONE")


if __name__ == "__main__":
    sys.exit(main())
