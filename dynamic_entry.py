"""dynamic_entry.py — the flow-signature entry engine (shadow first).

User 2026-12-05 fast track: "next week is the real test bed for the UW
then week after live... don't play me down." This is the uncalled-class
capture: the tape shows the signature (smart-money accumulation at a
strike) BEFORE James's message — the entry rides the PRINT, not the post.

THE SIGNATURE (the trigger), inside the window (default 10 min):
  - one strike + type + expiry collects >= MIN_PREMIUM tagged premium
    in ONE direction (the UW tags: bullish/bearish), and
  - >= MIN_PRINTS prints cluster there, and
  - the net is >= NET_DOMINANT of the tagged premium one way.
THE ENTRY GATE (the doctrine stays — "a wrong trade is worse than a
missed one"): the class filter (the credit-spread shapes he trades:
SPX/SPY/QQQ, the 0DTE-2wk window, the width band), the price check
(enter at the print's theo level — no chase past TOLERANCE), 1 lot.
THE EXITS: the D248 regime (his words / the level / the bell) + the
flow-flip (the net flips at the strike) + the persistent-break stop.

MODE: shadow (log + paper rows, NEVER orders) until the scorecard shows
the rate (~20 signals) and the user gives the live word. The switch is
CFG["flow_entry_mode"] — default "shadow". The fail-safe: no key / no
rows / no network -> no signal (never a guess).

Run: python dynamic_entry.py [SPY]   (the weekend scan prints the
signatures the window would have fired on)
"""
import csv
import datetime
import json
import pathlib

import flow_feed

HERE = pathlib.Path(__file__).resolve().parent
SHADOW = HERE / "flow_shadow.csv"
COLS = ["ts", "ticker", "strike", "type", "expiry", "direction",
        "premium", "prints", "net", "theo", "mode", "note"]
MIN_PREMIUM = 50000.0         # his class: 10-15 lots x a $5 spread ~= $50-75k
MIN_PRINTS = 1                # his 15-lot sweep can be ONE print
NET_DOMINANT = 0.70           # the net / the tagged must point one way
CLASS_WIDTH = 15.0            # the spread wing (the class template)
TOLERANCE = 0.10              # the entry may not chase >10% past the print


def _rows(ticker, minutes=10):
    return flow_feed.flow_recent(flow_feed.uw_ticker(ticker),
                                min_premium=25000) or []


def signatures(ticker, minutes=10):
    """The flow signatures in the window: the accumulating strikes."""
    rows = _rows(ticker, minutes)
    if not rows:
        return []
    import datetime as _dt
    cut = _dt.datetime.now(_dt.timezone.utc) - _dt.timedelta(minutes=minutes)
    groups = {}
    for r in rows:
        if not isinstance(r, dict):
            continue
        ts = str(r.get("executed_at") or r.get("nbbo_ask_time") or "")
        if ts:
            try:
                if _dt.datetime.fromisoformat(ts.replace("Z", "+00:00")) < cut:
                    continue
            except Exception:
                pass
        tags = [str(x).lower() for x in (r.get("tags") or [])]
        sent = ("bullish" if "bullish" in tags
                else "bearish" if "bearish" in tags else "")
        prem = flow_feed._num(r.get("premium"))
        if not prem and r.get("theo") is not None:
            prem = flow_feed._num(r.get("theo")) * flow_feed._num(r.get("size")) * 100
        try:
            key = (float(r.get("strike")), str(r.get("option_type") or "")[:1],
                   str(r.get("expiry") or "")[:10])
        except (TypeError, ValueError):
            continue
        g = groups.setdefault(key, {"prem": 0.0, "net": 0.0, "prints": 0,
                                    "theo": 0.0, "sent": sent})
        g["prem"] += prem
        g["prints"] += 1
        g["theo"] = flow_feed._num(r.get("theo")) or g["theo"]
        g["net"] += prem if sent == "bullish" else (-prem if sent == "bearish" else 0)
    out = []
    for (k, rt, exp), g in groups.items():
        if g["prem"] < MIN_PREMIUM or g["prints"] < MIN_PRINTS:
            continue
        dom = abs(g["net"]) / g["prem"] if g["prem"] else 0
        if dom < NET_DOMINANT or not g["net"]:
            continue
        out.append({"ticker": flow_feed.uw_ticker(ticker), "strike": k,
                    "type": "call" if rt == "c" else "put",
                    "expiry": exp,
                    "direction": "bullish" if g["net"] > 0 else "bearish",
                    "premium": round(g["prem"]), "prints": g["prints"],
                    "net": round(g["net"]), "theo": g["theo"],
                    "dominance": round(dom, 2)})
    out.sort(key=lambda x: -x["premium"])
    return out


def shadow_row(sig, note=""):
    """One shadow row: the paper trade the class template would take."""
    wing = CLASS_WIDTH if sig["type"] == "put" else CLASS_WIDTH
    row = {"ts": datetime.datetime.now(datetime.timezone.utc).isoformat(),
           "ticker": sig["ticker"], "strike": sig["strike"],
           "type": sig["type"], "expiry": sig["expiry"],
           "direction": sig["direction"], "premium": sig["premium"],
           "prints": sig["prints"], "net": sig["net"], "theo": sig["theo"],
           "mode": "shadow", "note": note or
           f"class spread {sig['strike']:g}/{sig['strike'] - wing:g}"
           if sig["type"] == "put" else
           f"class spread {sig['strike']:g}/{sig['strike'] + wing:g}"}
    new = not SHADOW.exists()
    with SHADOW.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        if new:
            w.writeheader()
        w.writerow(row)
    return row


def scan(tickers=("SPY", "SPX500", "QQQ"), minutes=10, quiet=False):
    """The shadow scan: the signatures -> the shadow rows. Returns the hits."""
    hits = []
    for tk in tickers:
        try:
            sigs = signatures(tk, minutes)
        except Exception:
            sigs = []
        for s in sigs:
            hits.append(shadow_row(s))
            if not quiet:
                print(f"  SIGNATURE {s['ticker']} {s['strike']:g}{s['type'][0].upper()}"
                      f" {s['expiry']} {s['direction']} "
                      f"${s['premium']:,} / {s['prints']} prints (dom {s['dominance']:.0%})")
    return hits


if __name__ == "__main__":
    import sys
    tk = sys.argv[1] if len(sys.argv) > 1 else None
    mins = 60 * 24 if (tk and tk.endswith(":24h")) else 10
    if tk and tk.endswith(":24h"):
        tk = tk[:-4]
    tickers = (tk,) if tk else ("SPY", "SPX500", "QQQ")
    print(f"FLOW-SIGNATURE SCAN ({mins} min window, SHADOW mode)")
    hits = scan(tickers, mins)
    print(f"{len(hits)} signature(s) -> flow_shadow.csv")
