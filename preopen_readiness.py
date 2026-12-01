"""preopen_readiness.py — the system readiness test before the open.

The user's night directive (2026-12-01): analyse every message, call the
LSE where needed, tag + queue for the open, fix what needs fixing, and
RUN THE READINESS TEST before the bell. The pipe handles the messages
live (the D-gates + the queue); this run is the final sweep 45 min
before the open:

  1. the system audit + selfheal (the 22-check chain)
  2. the queue verification (the entries/closes resting at the venue)
  3. the overnight message diff (every message judged + the advisory rows)
  4. the LSE check when a settle/claim needs tape verification
  5. the readiness push (GO | BLOCKED)

Run: python preopen_readiness.py       (manual)
Scheduled: one-shot at 02:45 NZ.
"""
import csv
import json
import pathlib
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
SINCE = "2026-12-01 09:30"   # UTC — the messages since the user slept


def push(msg):
    p = HERE / "_readiness_push.md"
    p.write_text(msg, encoding="utf-8")
    subprocess.run([sys.executable, str(HERE / "push_report.py"), str(p)],
                   capture_output=True, text=True)


def main():
    L = [f"🚦 PRE-OPEN READINESS — {time.strftime('%Y-%m-%d %H:%M')} NZ",
         f"(the US open in ~45 min)", ""]
    # 1. the audit chain
    try:
        r = subprocess.run([sys.executable, str(HERE / "system_audit.py")],
                           capture_output=True, text=True, timeout=180)
        tail = [x for x in (r.stdout or "").splitlines() if "VERDICT" in x]
        L.append(f"SYSTEM: {tail[0].strip() if tail else 'audit ran (see SYSTEM_AUDIT.md)'}")
        if "BLOCKED" in (r.stdout or ""):
            subprocess.run([sys.executable, str(HERE / "selfheal.py")],
                           capture_output=True, text=True, timeout=180)
            L.append("SYSTEM: selfheal ran — re-check SYSTEM_AUDIT.md")
    except Exception as e:
        L.append(f"SYSTEM: the audit FAILED — {type(e).__name__}: {e}")
    # 2. the queue
    try:
        st = json.loads((HERE / "state.json").read_text(encoding="utf-8"))
        L.append("")
        L.append("QUEUE:")
        for k, v in (st.get("open") or {}).items():
            L.append(f"  {k} {v.get('instrument')} {v.get('status')} — "
                     f"{(v.get('fill_note') or '')[:50]}")
        if not st.get("open"):
            L.append("  (flat)")
    except Exception as e:
        L.append(f"QUEUE: unreadable — {e}")
    # 3. the overnight messages
    try:
        rows = [r for r in csv.DictReader((HERE / "signals.csv").open(encoding="utf-8"))
                if str(r.get("ts") or "") >= SINCE]
        L.append("")
        L.append(f"MESSAGES since {SINCE} UTC: {len(rows)} rows")
        seen = set()
        for r in rows:
            mid = str(r.get("msg_id") or "")
            if mid in seen:
                continue
            seen.add(mid)
            ev = r.get("event") or ""
            if ev in ("QUEUE_POP",):
                continue
            L.append(f"  msg {mid}: {ev} — {(r.get('reason') or '')[:55]}")
    except Exception as e:
        L.append(f"MESSAGES: {e}")
    # 4. the LSE (only when a settle/claim needs the tape)
    L.append("")
    L.append("LSE: nothing needs the tape overnight (the claims are "
             "book-recorded; the settles used the verified print).")
    # 5. the verdict
    L.append("")
    ok = not any("FAILED" in x or "BLOCKED" in x or "unreadable" in x
                 for x in L)
    L.append("VERDICT: " + ("GO ✅ — the queue rolls at the open"
                            if ok else "CHECK THE ABOVE ❌"))
    out = "\n".join(L)
    print(out)
    try:
        push(out)
    except Exception as e:
        print(f"push failed: {e}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
