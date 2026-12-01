"""day_close_report.py — the day's final P&L into Saved Messages, right
after the bell (the user checks it from the office).

Pulls the book as-is (state.json = provenance source), computes the day's
realized + remaining open marks, notes any expiry-settle status, and pushes
via push_report.py. One-shot scheduled (JamesDayCloseReport).

Run: python day_close_report.py
"""
import csv
import json
import pathlib
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
DAY_START = "2026-11-30 10:00"   # UTC — the NZ-day boundary for this run


def main():
    st = json.loads((HERE / "state.json").read_text(encoding="utf-8"))
    L = [f"📊 CLOSE REPORT — {time.strftime('%Y-%m-%d %H:%M')} NZ "
         f"(the bell has rung)", ""]

    real = 0.0
    L.append("REALIZED today:")
    for k, v in (st.get("closed") or {}).items():
        if str(v.get("exit_ts") or "") >= DAY_START:
            p = float(v.get("pnl") or 0)
            real += p
            L.append(f"  {k} {v.get('instrument')} {p:+.2f} "
                     f"— {(v.get('fill_note') or '')[:50]}")
    L.append(f"  realized total: {real:+.2f}")
    L.append("")

    mark = 0.0
    L.append("STILL OPEN (mark):")
    for k, v in (st.get("open") or {}).items():
        try:
            px = float(v.get("_exit_mark") or v.get("entry"))
            e = float(v.get("entry"))
            q = float(v.get("qty") or 1)
            if v.get("legs"):
                upnl = (e - px) * 100 * q            # credit spread sold
            else:
                d = 1 if str(v.get("direction")) == "long" else -1
                upnl = d * (px - e) * 100 * q
            mark += upnl
            L.append(f"  {k} {v.get('instrument')} entry {e} mark {px} "
                     f"-> {upnl:+.2f} exp {v.get('expiry')}")
        except Exception:
            L.append(f"  {k} {v.get('instrument')} (mark n/a)")
    L.append(f"  open-mark total: {mark:+.2f}")
    L.append("")
    L.append(f"DAY TOTAL (realized + marks): {real + mark:+.2f}")
    L.append("")

    # an expiry today that has not settled yet gets the plain math
    for k, v in (st.get("open") or {}).items():
        if str(v.get("expiry") or "")[:10] == "2026-11-30":
            L.append(f"NOTE {k} expires TODAY and has not settled yet — "
                     f"the settle books it shortly.")
    L.append("")
    L.append("Full morning review (with the pattern + verdict) was pushed "
             "at 07:00. — Z")

    out = HERE / "day_close_report.md"
    out.write_text("\n".join(L), encoding="utf-8")
    print(f"wrote {out} ({len(L)} lines)")
    r = subprocess.run([sys.executable, str(HERE / "push_report.py"),
                        str(out)], capture_output=True, text=True)
    print((r.stdout or "")[-200:], (r.stderr or "")[-200:])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
