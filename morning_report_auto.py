"""morning_report_auto.py — the unattended overnight-session report.

Built for the 2026-11-30 night watch (the user asleep): compiles every
trade, message, and advisory row since the cutoff straight from the book
(PROVENANCE-CHECKED: state.json/ledgers are the source of truth) and
pushes morning_review_1201.md to Saved Messages via push_report.py.

Run: python morning_report_auto.py [cutoff_utc "2026-11-30 10:30"]
"""
import csv
import json
import pathlib
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
CUTOFF = sys.argv[1] if len(sys.argv) > 1 else "2026-11-30 10:30"


def rows_since(path, cutoff, ts_col="ts"):
    p = HERE / path
    if not p.exists():
        return []
    out = []
    for r in csv.DictReader(p.open(encoding="utf-8")):
        if str(r.get(ts_col) or "") >= cutoff:
            out.append(r)
    return out


def main():
    st = json.loads((HERE / "state.json").read_text(encoding="utf-8"))
    L = [f"☀️ AUTO MORNING REPORT — built {time.strftime('%Y-%m-%d %H:%M')} NZ",
         f"window: since {CUTOFF} UTC. Figures read from the book.", ""]

    L.append("(a) OPEN BOOK")
    for k, v in (st.get("open") or {}).items():
        L.append(f"- {k} {v.get('instrument')} {v.get('direction')} "
                 f"entry {v.get('entry')} status {v.get('status')} "
                 f"order {v.get('order_id')} exp {v.get('expiry')} "
                 f"— {(v.get('fill_note') or '')[:60]}")
    L.append("")
    L.append("(b) TRADES CLOSED SINCE THE CUTOFF")
    cl = [v for v in (st.get("closed") or {}).values()
          if str(v.get("exit_ts") or "") >= CUTOFF]
    if not cl:
        L.append("- none")
    for v in cl:
        L.append(f"- {v.get('id')} {v.get('instrument')} {v.get('direction')} "
                 f"entry {v.get('entry')} exit {v.get('exit_price')} "
                 f"pnl {v.get('pnl')} — {(v.get('fill_note') or '')[:70]}")
    L.append("")

    L.append("(c) MESSAGES JUDGED SINCE THE CUTOFF")
    ms = [r for r in rows_since("signals.csv", CUTOFF)
          if r.get("event") in ("ORDER", "PENDING", "EXIT", "NARRATIVE",
                                "PREDICTION", "STATUS", "SNAPSHOT", "SKIP",
                                "PREDICTIVE", "RESEND", "LOGGED", "TRIGGER",
                                "LEVELS", "ARMED_BRACKET", "PATTERN")]
    if not ms:
        L.append("- none")
    for r in ms:
        L.append(f"- {r.get('ts', '')[:16]} msg {r.get('msg_id')} "
                 f"{r.get('event')} {r.get('instrument') or ''} — "
                 f"{(r.get('reason') or '')[:60]}")
    L.append("")

    for name, path in (("B2 advisories", "b2_advisory.csv"),
                       ("Mental advisories", "mental_advisory.csv")):
        L.append(f"(d) {name.upper()} SINCE THE CUTOFF")
        rs = rows_since(path, CUTOFF)
        if not rs:
            L.append("- none")
        for r in rs:
            L.append(f"- msg {r.get('msg_id')} {r.get('kind')} "
                     f"[{r.get('score')}] {(r.get('advisory') or r.get('direction') or '')[:60]}")
        L.append("")

    L.append("(e) SYSTEM")
    a = HERE / "SYSTEM_AUDIT.md"
    L.append(f"- last audit: {(a.read_text(encoding='utf-8')[:300] if a.exists() else 'n/a')}".replace("\n", " | "))
    L.append("")
    L.append("REMINDER: today is the Tradier sandbox swap day — regenerate")
    L.append("from the production login only AFTER the session closes.")
    L.append("")

    out = HERE / "morning_review_1201.md"
    out.write_text("\n".join(L), encoding="utf-8")
    print(f"wrote {out} ({len(L)} lines)")
    r = subprocess.run([sys.executable, str(HERE / "push_report.py"),
                        str(out)], capture_output=True, text=True)
    print((r.stdout or "")[-200:], (r.stderr or "")[-200:])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
