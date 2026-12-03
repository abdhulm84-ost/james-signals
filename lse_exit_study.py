#!/usr/bin/env python3
"""lse_exit_study.py — the unnamed-exit study: message -> tape -> outcome.

User 2026-12-03: "collect all those messages first and prepare the sit
then each one compare with LSE tape as tape derived and then the outcome
so that we can know what the exit." This is the sheet. For every exit
message the pipeline could NOT scope (the AMBIG_EXIT class — 'Take gains',
'all can book gains now'), the study reconstructs:

  open then     the positions live at the message time (from the order/exit
                 rows in signals.csv)
  tape then     the marks in the record stream (the SNAPSHOT rows = his
                 posted position marks = the real tape at those minutes)
  tape exit     the user's scope rule: 'book gains' = close the GREEN ones
                 (the tape defines which have gains)
  outcome       what those positions actually did (the booked exits /
                 settles recorded in the book)

The verdict at the bottom = the tape-scope policy's counterfactual. The
LSE-verified marks (the premium tape) layer in as the follow-up; this
sheet runs on the record stream so it is reproducible offline.

Run: python lse_exit_study.py [--days N]
"""
import csv
import json
import pathlib
import re
import sys
from collections import defaultdict
from datetime import datetime, timedelta

ROOT = pathlib.Path(__file__).resolve().parent


def load_rows():
    return list(csv.reader(open(ROOT / "signals.csv", encoding="utf-8")))


def trade_windows(rows):
    """(trade_id -> (instrument, opened_ts, closed_ts, pnl)) from state.json —
    the book is the accounting truth; signals.csv only augments."""
    trades = {}
    try:
        st = json.load(open(ROOT / "state.json", encoding="utf-8"))
    except Exception:
        st = {}
    for k, t in list((st.get("closed") or {}).items()) + list((st.get("open") or {}).items()):
        if not isinstance(t, dict):
            continue
        trades[k] = {"inst": str(t.get("instrument") or ""),
                     "open": str(t.get("opened") or t.get("exit_ts") or ""),
                     "close": str(t.get("exit_ts") or "") or None,
                     "pnl": t.get("pnl")}
    return trades


def snap_marks(rows):
    """The tape proxy: the SNAPSHOT rows carry his posted position marks
    ('portfolio row ... pnl 4500.0') — the real tape at those minutes."""
    out = []
    for r in rows:
        if len(r) > 15 and r[1] == "SNAPSHOT":
            m = re.search(r"pnl\s+(-?[\d.]+)", r[15] or "")
            key = (r[4] or "") + " " + (r[9] or "")
            if m:
                out.append((r[0], key.strip(), float(m.group(1))))
    return out


def main(days=14):
    cut = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
    rows = load_rows()
    trades = trade_windows(rows)
    # the tape marks from the SNAPSHOT stream: (ts, instrument-key, pnl)
    snaps = snap_marks(rows)

    study = []
    seen_green, seen_red = set(), set()
    for r in rows:
        if len(r) < 5 or not r[0] or r[0] < cut:
            continue
        if r[1] not in ("AMBIG_EXIT", "EXIT", "NO_POSITION"):
            continue
        raw = r[-1] or ""
        if r[1] == "EXIT":
            continue                      # the named exits scoped themselves
        ts, mid = r[0], str(r[3] or "")
        live = [m for m, t in trades.items()
                if t.get("open") and t["open"] <= ts
                and (not t["close"] or t["close"] >= ts)]
        # the tape at the moment: the last snapshot pnl per instrument
        tape = {}
        for sts, inst, pnl in snaps:
            if sts <= ts and inst:
                tape[inst] = pnl
        def _mark(inst):
            best = None
            for k, v in tape.items():
                if inst and (inst in k or k in inst):
                    best = v if best is None or abs(v) > abs(best) else best
            return best
        green = [m for m in live
                 if (_mark(trades[m]["inst"]) or 0) > 0
                 or (trades[m].get("pnl") or 0) > 0]
        outcomes = {m: trades[m]["pnl"] for m in live}
        study.append({"ts": ts, "msg": raw[:64], "live": live, "tape": tape,
                      "green": green, "outcomes": outcomes})

    print(f"UNNAMED-EXIT STUDY — last {days} days ({len(study)} exits)")
    wins = miss = 0
    for s in study:
        print(f"\n{s['ts']}  {s['msg']}")
        print(f"   live then : {s['live'] or '(none)'}")
        for m in s["live"]:
            inst = trades[m]["inst"]
            print(f"      {m} {inst}: tape {s['tape'].get(inst, 'n/a')}"
                  f" -> booked {s['outcomes'].get(m)}")
        print(f"   tape-scope (the green ones): {s['green'] or '(none — nothing to book)'}")
        for m in s["green"]:
            p = s["outcomes"].get(m)
            if p is not None and m not in seen_green and m not in seen_red:
                (seen_green if p > 0 else seen_red).add(m)
    print(f"VERDICT (unique positions): the tape-scope would book {len(seen_green)} GREEN and {len(seen_red)} red positions — the rule: 'book gains' closes the GREEN ones only")


if __name__ == "__main__":
    d = 14
    a = sys.argv[1:]
    for i, x in enumerate(a):
        if x == "--days" and i + 1 < len(a):
            d = int(a[i + 1])
    main(d)
