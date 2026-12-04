#!/usr/bin/env python3
"""transfer_scorecard.py — the win-transfer KPI: HIS wins → OURS.

The user's aim (2026-12-03): "we transfer his wins to ours — that shud be
the aim... work hard on increasing his win rates to us." This is the
scoreboard. Size-neutral, so the lots engine cannot flatter it:

  capture%        of his tradeable class calls, how many we took
  win-transfer%   of the wins available in that class, how many we booked
                  green  =  captured-wins / (captured-wins + missed-wins)
  class net       our booked P&L on the class (the tape column when present)

The deliberate skips (lotto / futures / predictions) are excluded from the
denominator by policy. Missed-wins come from the park counterfactual
(park_outcomes.would_pnl) — the scored record of what a skipped call
would have done. Target line: 65%+.

Run: python transfer_scorecard.py [--days N | --all]
"""
import csv
import json
import pathlib
import re
import sys
from datetime import datetime, timedelta

ROOT = pathlib.Path(__file__).resolve().parent
CLASS = re.compile(r"\bSell\b.+\bn\s*Buy\b.+\bcollect\b|\bBuy\b.+\bn\s*Sell\b.+\bcollect\b", re.I)
SKIP = re.compile(r"\b(lotto|futures?|prediction|predict)\b", re.I)


def main(days=7, show_all=False):
    cut = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
    trades = {}
    try:
        st = json.load(open(ROOT / "state.json", encoding="utf-8"))
        for t in list((st.get("closed") or {}).values()) + list((st.get("open") or {}).values()):
            if t.get("msg_id") is not None:
                trades[str(t["msg_id"])] = t
    except Exception:
        pass

    calls, traded, wins_captured, wins_missed, losses_captured = 0, 0, 0, 0, 0
    net = 0.0
    per = {}
    rows_raw = []
    for r in csv.reader(open(ROOT / "signals.csv", encoding="utf-8")):
        rows_raw.append(r)
        if len(r) < 4 or not r[0] or r[0] < (cut if not show_all else ""):
            continue
        if r[1] not in ("ORDER", "PARKED", "CONFIDENCE", "EXIT", "NO_TRADE"):
            continue
        raw = r[-1] or ""
        if not CLASS.search(raw) or SKIP.search(raw):
            continue
        mid = str(r[3] or "")
        if not mid or mid.endswith("R"):
            continue
        rec = (r[0][:10], r[1], raw.split("\n")[0][:52], mid)
        # one call = one message: the ORDER verdict wins the row choice
        if mid not in per or r[1] == "ORDER":
            per[mid] = rec
    rows = sorted(per.values())
    rows_all = rows_raw
    for (ts, verdict, txt, mid) in rows:
        calls += 1
        t = trades.get(mid)
        if verdict == "ORDER" and t is not None and t.get("pnl") is not None:
            traded += 1
            p = float(t["pnl"])
            net += p
            if p > 0:
                wins_captured += 1
            else:
                losses_captured += 1

    for r in csv.DictReader(open(ROOT / "park_outcomes.csv", encoding="utf-8")):
        ts = (r.get("ts") or "")[:10]
        if not show_all and ts and ts < cut:
            continue
        body = (r.get("body") or "") + " " + (r.get("raw") or "")
        if not CLASS.search(body) or SKIP.search(body):
            continue
        try:
            v = float(r.get("would_pnl") or "")
        except ValueError:
            continue
        if abs(v) > 3000:            # the typo-width class — not a real call
            continue
        if v > 0:
            wins_missed += 1

    denom = wins_captured + wins_missed
    transfer = 100.0 * wins_captured / denom if denom else 0.0
    capture = 100.0 * traded / calls if calls else 0.0
    print(f"TRANSFER SCORECARD — last {days} days" + ("" if not show_all else " (ALL)"))
    print(f"  his tradeable class calls : {calls}")
    print(f"  captured (traded)         : {traded}   ({capture:.0f}%)")
    print(f"  wins captured / missed    : {wins_captured} / {wins_missed}")
    print(f"  WIN-TRANSFER              : {transfer:.0f}%   (target 65%)")
    print(f"  class net (booked)        : {net:+.0f}")
    # D234: the production-estimate — the real-mark read where recorded
    # (the tape) else the booked, minus the modeled round-trip commission.
    # The sandbox fills are simulated; this is the number to trust.
    try:
        import james_pipe as _jp
        prod = 0.0
        comm = 0.0
        for k, t in trades.items():
            if not isinstance(t, dict):
                continue
            ts = str(t.get("exit_ts") or "")
            if not show_all and (not ts or ts[:10] < cut):
                continue                     # the same window as the board
            v = t.get("tape_pnl")
            _bk = t.get("pnl")
            try:
                if v is not None and _bk is not None and                         abs(float(v) - float(_bk)) > max(300.0, 0.5 * abs(float(_bk))):
                    v = None     # D235: the tape diverges impossibly from the
                                 # booked on the same trade = the phantom mark
                                 # (the crash's gappy mids) — unverified, the
                                 # booked stands (the no-hallucinate rule)
            except (TypeError, ValueError):
                v = None
            if v is None:
                v = _bk
            if v is None:
                continue
            try:
                v = float(v)
            except (TypeError, ValueError):
                continue
            if abs(v) > 3000:
                continue                     # the crash-booking artifacts
            prod += v
            comm += float(_jp.commission_of(t))
        print(f"  production-estimate       : ${prod - comm:+.0f}"
              f"   (the tape where recorded else booked; less the ${comm:.0f} modeled commission)")
    except Exception as e:
        print(f"  production-estimate       : unavailable ({type(e).__name__})")
    # ---- the FUTURES-PLAN class (the D213 brackets): his daily S/R + view
    # maps. The score decides when this lane earns real sizing (the user:
    # 'if it scoring well then we will find suitable to start paper trade
    # them'). The 2026-12-04 baseline: 11 fired, 6W/5L, net -$105.
    try:
        plan_rows = [r for r in rows_all if len(r) > 1 and r[1] == "ARMED_BRACKET"]
        fired = [(k, t) for k, t in trades.items()
                 if isinstance(t, dict)
                 and str(t.get("rationale") or "").startswith("armed bracket")]
        pw = pl = 0
        pnet = 0.0
        for k, t in fired:
            v = t.get("pnl")
            if v is None:
                continue
            v = float(v)
            pnet += v
            if v > 0:
                pw += 1
            elif v < 0:
                pl += 1
        print(f"  FUTURES-PLAN (the brackets)  : {len(plan_rows)} armed / "
              f"{pw + pl} scored  {pw}W/{pl}L  net ${pnet:+.0f}")
        print(f"      (holds at small size until the re-score turns positive)")
    except Exception as e:
        print(f"  FUTURES-PLAN: unavailable ({type(e).__name__})")
    # D245: the flow-confidence line — the UW feed when keyed (the OPRA
    # sub), else the LSE window; the reads count from the CONFIDENCE rows.
    try:
        import flow_feed
        src = "uw" if flow_feed._key() else "lse"
        ag = op = mx = 0
        for row in csv.reader(open(ROOT / "signals.csv", encoding="utf-8")):
            if len(row) > 14 and row[1] == "CONFIDENCE":
                why = row[14] or ""
                if "flow " in why:
                    if "agrees" in why:
                        ag += 1
                    elif "vs our" in why:
                        op += 1
                    elif "flow MIXED" in why:
                        mx += 1
        print(f"  FLOW-CONFIDENCE ({src})        : {ag + op + mx} reads"
              f" — {ag} agree / {op} oppose / {mx} mixed")
    except Exception as e:
        print(f"  FLOW-CONFIDENCE: unavailable ({type(e).__name__})")
    print(f"  TAPE-SCOPE verdict          : the unnamed 'book gains' closes "
          f"the GREEN ones only (the study: 19 GREEN vs 8 red)")
    if rows:
        print("  recent calls:")
        for x in rows[-10:]:
            print(f"    {x[0]}  {x[1]:>6}  {x[2]:<9} {x[3]}")


if __name__ == "__main__":
    args = sys.argv[1:]
    show_all = "--all" in args
    days = 7
    for i, a in enumerate(args):
        if a == "--days" and i + 1 < len(args):
            days = int(args[i + 1])
    main(days=days, show_all=show_all)
