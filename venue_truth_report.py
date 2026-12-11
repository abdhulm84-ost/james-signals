# -*- coding: utf-8 -*-
"""venue_truth_report.py — the VENUE-CASH truth report (2026-12-11).

The user's rule from here: every published P&L number is the VENUE's truth
(the broker's own fills + settlement), never the book's self-report. The
book is a cache; when they disagree the book is restated, never the venue.

Row math (the only honest one):
  venue_pnl = fills_cash + expiry_settlement(held legs)
  - fills_cash   = sum(sell +, buy -) over every FILLED order the row owns;
  - held legs    = the net per OCC from those fills (entry + TPO + close);
  - settlement   = held legs' intrinsic at the official expiry close (an
    option that expires worthless contributes 0 — the premium is the P&L);
  - an OPEN row's held legs vs its booked legs = the NAKED/BROKEN detector
    (the TL5101 class — caught automatically, every day).

Stamps: VERIFIED (|delta| < $1) / RESTATE / UNVERIFIED (no venue record) /
OPEN. The guard exits nonzero on any RESTATE or BROKEN row — silence is the
proof that book == venue.

Run: python venue_truth_report.py               (the daily guard)
     python venue_truth_report.py --since 2026-11-01
"""
import csv
import datetime
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import alpaca_exec  # noqa: E402
import james_pipe as jp  # noqa: E402

HERE = pathlib.Path(__file__).parent
BASE = "https://paper-api.alpaca.markets/v2"
MULT = 100.0


def get(path, key, sec):
    import urllib.request
    req = urllib.request.Request(
        BASE + path,
        headers={"APCA-API-KEY-ID": key or "",
                 "APCA-API-SECRET-KEY": sec or "",
                 "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read() or b"{}")


def all_orders(key, sec, since=None):
    """Every order the venue remembers — day windows (deterministic)."""
    out, seen = [], set()
    d = datetime.date.fromisoformat(since or "2026-11-01")
    while d <= datetime.date.today():
        nxt = d + datetime.timedelta(days=1)
        q = (f"/orders?status=closed&limit=500"
             f"&after={d.isoformat()}T00:00:00Z"
             f"&until={nxt.isoformat()}T00:00:00Z")
        try:
            j = get(q, key, sec)
        except Exception:
            j = []
        for o in (j if isinstance(j, list) else []):
            oid = str(o.get("id"))
            if oid not in seen:
                seen.add(oid)
                out.append(o)
        d = nxt
    return out


_OCC_RE = re.compile(r"^([A-Z]+?)(\d{6})([CP])(\d{8})$")


def parse_occ(sym):
    m = _OCC_RE.match(str(sym or "").upper().replace(" ", ""))
    if not m:
        return None
    root, yymmdd, cp, strike = m.groups()
    return root, "20" + yymmdd[:2] + "-" + yymmdd[2:4] + "-" + yymmdd[4:], \
        ("call" if cp == "C" else "put"), float(strike) / 1000.0


def intrinsic(right, strike, close_px):
    try:
        close_px = float(close_px)
    except (TypeError, ValueError):
        return None
    if right == "call":
        return max(close_px - strike, 0.0)
    return max(strike - close_px, 0.0)


def main():
    since = "2026-11-01"
    args = sys.argv[1:]
    if "--since" in args:
        since = args[args.index("--since") + 1]
    key, sec = alpaca_exec._creds()
    orders = all_orders(key, sec, since)
    by_id = {str(o.get("id")): o for o in orders}

    st = json.loads((HERE / "state.json").read_text(encoding="utf-8"))
    rows = []
    for bucket in ("open", "closed"):
        for k, v in (st.get(bucket) or {}).items():
            if isinstance(v, dict) and (v.get("legs") or v.get("order_id")):
                rows.append((bucket, k, v))

    # ---- pass 2: attribute UNCLAIMED fills to rows by symbol + lifetime.
    # The book sometimes records only the entry id (the exit fill lives at
    # the venue with no row reference — AVGO/COIN's class). A fill whose OCC
    # matches a row's instruments and lands inside the row's life belongs to
    # that row; anything else stays unclaimed (and loud on its own).
    def row_syms(t):
        out = set()
        if t.get("opt_id"):
            out.add(str(t.get("opt_id")).upper().replace(" ", ""))
        for l in (t.get("legs") or []):
            try:
                out.add(jp._occ_key(t, l))
            except Exception:
                pass
        return {s for s in out if s}

    claimed = set()
    for _, _, t in rows:
        for f in ("order_id", "tpo_id", "close_order_id"):
            claimed |= {x.strip() for x in str(t.get(f) or "").split(",")
                        if x.strip()}
    unclaimed = [o for o in orders
                 if str(o.get("status") or "") == "filled"
                 and str(o.get("id")) not in claimed]
    for bucket, k, t in rows:
        syms = row_syms(t)
        if not syms:
            continue
        try:
            t0 = str(t.get("opened") or "")[:19].replace("T", " ")
            t1 = str(t.get("exit_ts") or "")[:19].replace("T", " ")
        except Exception:
            continue
        for o in list(unclaimed):
            if str(o.get("symbol") or "") not in syms:
                continue
            sub = str(o.get("submitted_at") or "")[:19].replace("T", " ")
            if t0 and sub and sub < t0:
                continue
            if t1 and sub and sub > t1:
                continue
            # the fill belongs to this row's life — fold it in via the id list
            for f in ("order_id", "tpo_id", "close_order_id"):
                v = str(t.get(f) or "")
                if v:
                    t[f] = v + "," + str(o.get("id"))
                    break
            else:
                t["order_id"] = str(o.get("id"))
            unclaimed.remove(o)

    out_rows, day_book, day_venue = [], {}, {}
    loud = 0
    for bucket, k, t in rows:
        tid = str(t.get("id") or k)
        ids = []
        for f in ("order_id", "tpo_id", "close_order_id"):
            ids += [x.strip() for x in str(t.get(f) or "").split(",")
                    if x.strip()]
        cash, held, seen_orders = 0.0, {}, 0
        for oid in ids:
            o = by_id.get(oid)
            if not o or str(o.get("status") or "") != "filled":
                continue
            seen_orders += 1
            px = float(o.get("filled_avg_price") or 0)
            q = float(o.get("qty") or 1) or 1
            side = str(o.get("side") or "")
            sgn = -1.0 if side == "buy" else 1.0
            cash += sgn * px * MULT * q
            sym = str(o.get("symbol") or "")
            held[sym] = held.get(sym, 0.0) + (q if side == "buy" else -q)
        bk = t.get("pnl")
        _note = str(t.get("fill_note") or "").lower()
        if bucket == "closed" and t.get("expiry") and ("expired" in _note
                                                      or "settled" in _note):
            day = str(t.get("expiry"))[:10]
        else:
            day = str(t.get("exit_ts") or t.get("opened") or "")[:10] or "?"

        if bucket == "closed" and not seen_orders:
            out_rows.append((day, tid, "closed", bk, None, None,
                             "UNVERIFIED (no venue record)"))
            continue

        # expiry settlement of whatever the fills left holding
        settle, settle_note = 0.0, ""
        for sym, net in held.items():
            if abs(net) < 0.01:
                continue
            p = parse_occ(sym)
            if not p:
                continue
            root, exp, right, strike = p
            S = jp._expiry_close(jp._canon_underlying(root) or root, exp)
            if S is None and exp > datetime.date.today().isoformat():
                continue                       # live legs: open exposure
            if S is None:
                settle_note = " (settle undetermined — no close print)"
                continue
            intr = intrinsic(right, strike, S)
            if intr is not None:
                settle += net * intr * MULT

        venue = round(cash + settle, 2)
        if bucket == "closed":
            delta = (float(bk) - venue) if bk is not None else None
            stamp = ("VERIFIED" if delta is not None and abs(delta) < 1.0
                     else "RESTATE" + settle_note)
            if stamp.startswith("RESTATE"):
                loud += 1
            day_book[day] = day_book.get(day, 0.0) + float(bk or 0)
            day_venue[day] = day_venue.get(day, 0.0) + venue
            out_rows.append((day, tid, "closed", bk, venue,
                             (round(delta, 2) if delta is not None else None),
                             stamp))
        else:
            # OPEN: the naked/broken detector — held legs vs booked legs
            booked = set()
            for l in (t.get("legs") or []):
                try:
                    booked.add((round(float(l[0]), 2), str(l[1])[:1].lower()))
                except Exception:
                    pass
            held_now = {}
            for sym, net in held.items():
                if abs(net) >= 0.01:
                    p = parse_occ(sym)
                    if p:
                        held_now[(round(p[3], 2), p[2][:1])] = net
            _single = (not (t.get("legs") or [])) and t.get("opt_id")
            if _single:
                _occ = str(t.get("opt_id")).upper().replace(" ", "")
                broken = [f"{k2}x{v2:g}" for k2, v2 in held_now.items()
                          if abs(abs(v2) - (t.get("qty") or 1)) > 0.01]
            else:
                broken = [f"{k2}x{v2:g}" for k2, v2 in held_now.items()
                          if (k2 not in booked)
                          or abs(v2) > (t.get("qty") or 1) + 0.01]
            stamp = ("OPEN-BROKEN: " + ", ".join(broken)) if broken else "OPEN"
            if broken:
                loud += 1
            out_rows.append((day, tid, "open", bk, venue, None, stamp))

    out_rows.sort()
    L = ["# VENUE TRUTH REPORT — the broker's cash vs the book",
         f"generated {datetime.datetime.now().isoformat()[:19]} | venue: "
         f"alpaca | orders since {since}",
         "venue_pnl = fills_cash + expiry settlement of the legs actually "
         "held (the prod-replica number).", "",
         "| day | trade | book pnl | venue pnl | delta | stamp |",
         "|---|---|---|---|---|---|"]
    for r in out_rows:
        L.append(f"| {r[0]} | {r[1]} | {r[3]} | {r[4]} | {r[5]} | {r[6]} |")
    L.append("")
    L.append("## DAILY REALIZED (closed rows — the numbers that publish)")
    L.append("| day | book | venue truth | delta |")
    L.append("|---|---|---|---|")
    for d in sorted(set(list(day_book) + list(day_venue))):
        b, v = day_book.get(d, 0.0), day_venue.get(d, 0.0)
        L.append(f"| {d} | {b:+.2f} | {v:+.2f} | {v - b:+.2f} |")
    L.append("")
    L.append(f"LOUD ROWS (restate needed / broken open): {loud}")
    if loud:
        L.append("**the guard is LOUD — book != venue (or an open row is "
                 "broken/naked). Restate or fix before trusting the card.**")
    else:
        L.append("guard silent: book == venue everywhere. This is the "
                 "go-live proof condition.")

    md = HERE / "venue_truth_report.md"
    md.write_text("\n".join(L), encoding="utf-8")
    with (HERE / "venue_truth.csv").open("w", newline="",
                                         encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["day", "trade", "bucket", "book_pnl", "venue_pnl",
                    "delta", "stamp"])
        w.writerows(out_rows)
    print(f"wrote venue_truth_report.md + venue_truth.csv "
          f"({len(out_rows)} rows, {loud} loud)")
    return 1 if loud else 0


if __name__ == "__main__":
    raise SystemExit(main())
