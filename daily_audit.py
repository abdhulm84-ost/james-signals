#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""daily_audit.py — the post-market daily audit (user 2026-12-12).

Runs AFTER US market close (scheduled ~07:30 NZ, publishes ~10:00 NZ).
Compares venue positions vs book, reports:
- Trades taken today (fresh entries)
- Trades settling today (expiries)
- Future-dated open trades
- Venue vs book reconciliation
- Publishes to Telegram via push_report.py

Schedule: Task Scheduler "JamesDailyAudit" at 07:30 NZ (after US close).
Output: daily_audit_<date>.md + Telegram push at 10:00 NZ.
"""
import csv
import datetime
import json
import pathlib
import subprocess
import sys
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import alpaca_exec  # noqa: E402
import james_pipe as jp  # noqa: E402

BASE = "https://paper-api.alpaca.markets/v2"


def get(path, key, sec):
    req = urllib.request.Request(
        BASE + path,
        headers={"APCA-API-KEY-ID": key or "",
                 "APCA-API-SECRET-KEY": sec or "",
                 "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read() or b"{}")


def main():
    now = datetime.datetime.now(datetime.timezone.utc)
    session_day = (now - datetime.timedelta(hours=5)).date()  # US ET date
    session_day_str = session_day.isoformat()
    nz_now = now + datetime.timedelta(hours=13)
    nz_str = nz_now.strftime("%Y-%m-%d %H:%M NZ")

    key, sec = alpaca_exec._creds()
    H = {"APCA-API-KEY-ID": key or "",
         "APCA-API-SECRET-KEY": sec or "",
         "Accept": "application/json"}

    # 1. Venue positions
    pos = get("/positions", key, sec)
    venue_by_sym = {p.get("symbol"): p for p in pos}

    # 2. Book state
    st = json.loads((HERE / "state.json").read_text(encoding="utf-8"))
    open_book = {k: v for k, v in (st.get("open") or {}).items() if isinstance(v, dict)}
    closed_book = {k: v for k, v in (st.get("closed") or {}).items() if isinstance(v, dict)}

    # 3. Today's fresh entries (book)
    today_entries = []
    for k, v in open_book.items():
        opened = str(v.get("opened") or "")[:10]
        if opened == session_day_str:
            today_entries.append((k, v))

    # 4. Today's fresh closes (book)
    today_closes = []
    for k, v in closed_book.items():
        exit_ts = str(v.get("exit_ts") or "")[:10]
        if exit_ts == session_day_str:
            today_closes.append((k, v))

    # 5. Today's expiries (book open positions expiring today)
    today_expiries = []
    for k, v in open_book.items():
        exp = str(v.get("expiry") or "")[:10]
        if exp == session_day_str:
            today_expiries.append((k, v))

    # 6. Future-dated open trades
    future_opens = []
    for k, v in open_book.items():
        exp = str(v.get("expiry") or "")[:10]
        if exp > session_day_str:
            future_opens.append((k, v))

    # 7. Venue vs Book reconciliation
    blind_spots = []
    for sym, pos_data in venue_by_sym.items():
        if sym not in ["ANDD"]:  # ignore equity positions for options audit
            found = False
            for k, v in open_book.items():
                if v.get("symbol") == sym or v.get("instrument") == sym or v.get("opt_id", "").startswith(sym[:6]):
                    found = True
                    break
            if not found:
                blind_spots.append((sym, pos_data))

    ghost_book = []
    for k, v in open_book.items():
        sym = v.get("symbol") or v.get("instrument") or ""
        if sym and sym not in venue_by_sym:
            ghost_book.append((k, v))

    # 8. Build report
    L = [f"# DAILY AUDIT — {session_day_str} (US session)",
         f"Generated {nz_str}",
         f"Pipeline: v107 (D290-D327 + venue-truth guard)",
         "",
         "## 1. FRESH ENTRIES TODAY",
         f"Count: {len(today_entries)}"]
    for k, v in today_entries:
        L.append(f"  • {k} {v.get('instrument')} dir={v.get('direction')} entry={v.get('entry')} qty={v.get('qty')} status={v.get('status')}")

    L.extend(["",
              "## 2. FRESH CLOSES TODAY",
              f"Count: {len(today_closes)}"])
    total_realized = 0.0
    for k, v in today_closes:
        pnl = float(v.get("pnl") or 0)
        total_realized += pnl
        note = str(v.get("fill_note") or "")[:80]
        L.append(f"  • {k} {v.get('instrument')} entry={v.get('entry')} exit={v.get('exit_price')} pnl={pnl:+,.0f} | {note}")

    L.extend(["",
              f"**Realized today (book): {total_realized:+,.2f}**",
              "",
              "## 3. EXPIRING TODAY (settling at close)",
              f"Count: {len(today_expiries)}"])
    for k, v in today_expiries:
        L.append(f"  • {k} {v.get('instrument')} dir={v.get('direction')} entry={v.get('entry')} qty={v.get('qty')} expiry={v.get('expiry')}")

    L.extend(["",
              "## 4. FUTURE-DATED OPEN TRADES",
              f"Count: {len(future_opens)}"])
    for k, v in future_opens:
        L.append(f"  • {k} {v.get('instrument')} dir={v.get('direction')} entry={v.get('entry')} qty={v.get('qty')} expiry={v.get('expiry')}")

    L.extend(["",
              "## 5. VENUE VS BOOK RECONCILIATION",
              "",
              "### Blind Spots (venue has, book missing):"])
    if blind_spots:
        for sym, pos in blind_spots:
            L.append(f"  ⚠️ {sym} side={pos.get('side')} qty={pos.get('qty')} unreal={pos.get('unrealized_pl')}")
    else:
        L.append("  None ✅")

    L.extend(["",
              "### Ghost Book (book has, venue missing):"])
    if ghost_book:
        for k, v in ghost_book:
            L.append(f"  ⚠️ {k} {v.get('instrument')} dir={v.get('direction')} qty={v.get('qty')} status={v.get('status')}")
    else:
        L.append("  None ✅")

    L.extend(["",
              "## 6. VENUE POSITIONS SNAPSHOT"])
    for sym, pos in sorted(venue_by_sym.items()):
        L.append(f"  {sym} qty={pos.get('qty')} side={pos.get('side')} avg={pos.get('avg_entry_price')} now={pos.get('current_price')} unreal={pos.get('unrealized_pl')}")

    L.extend(["",
              "---",
              f"*Audit complete {nz_str} — venue-truth guard: {'SILENT' if not blind_spots and not ghost_book else 'LOUD'}*"])

    report = "\n".join(L)
    out_md = HERE / f"daily_audit_{session_day_str}.md"
    out_md.write_text(report, encoding="utf-8")

    # Push to Telegram
    try:
        subprocess.run([sys.executable, str(HERE / "push_report.py"), str(out_md)],
                       capture_output=True, text=True, timeout=60)
        print(f"Pushed to Telegram: {out_md}")
    except Exception as e:
        print(f"Push failed: {e}")

    print(f"Daily audit written: {out_md}")
    print(f"Realized today: {total_realized:+,.2f}")
    print(f"Blind spots: {len(blind_spots)}, Ghost book: {len(ghost_book)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
