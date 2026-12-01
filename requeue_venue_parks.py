"""requeue_venue_parks.py — the venue-park RECOVERY (D208).

The 2026-12-01 wrong-guard episode parked 5 of his winners ("Tradier
placement failed: SPXW: not available on Alpaca") and NOTHING re-queued
them when the venue was fixed — his +$3,720 winner expired unplaced.
A park for a VENUE reason is not a judgment: the moment the venue is
healthy again, the entry must re-attempt through the pipeline (the
current gates judge it fresh — the expired ones park cleanly, the live
ones trade at his number).

Run: python requeue_venue_parks.py      (idempotent; safe to re-run)
"""
import csv
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
VENUE_PARK = re.compile(
    r"placement failed|not available on Alpaca|HTTP 5\d\d|the venue|"
    r"no quote to verify", re.I)


def main():
    p = HERE / "parking_lot.csv"
    if not p.exists():
        print("no parking lot")
        return 0
    rows = list(csv.DictReader(p.open(encoding="utf-8")))
    queued = []
    seen = set()
    place = HERE / "place.txt"
    existing = place.read_text(encoding="utf-8") if place.exists() else ""
    # the consumed re-places live in the ledger (msg_id "xxR") — skip those
    try:
        for lr in csv.DictReader((HERE / "signals.csv").open(encoding="utf-8")):
            _m = str(lr.get("msg_id") or "")
            if _m.endswith("R"):
                existing += _m + " "
    except Exception:
        pass
    for r in rows:
        why = r.get("reason") or ""
        if not VENUE_PARK.search(why):
            continue
        mid = str(r.get("msg_id") or "")
        text = (r.get("raw") or "").strip()
        if not mid or not text or mid in seen:
            continue
        seen.add(mid)
        rid = f"{mid}R"
        if rid in existing or f'"msg_id": "{rid}"' in existing:
            continue                      # already re-queued (4832R/4836R)
        norm = {"instrument": r.get("underlying") or "SPXW"}
        with place.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"norm": norm, "text": text,
                                "msg_id": rid}) + "\n")
        queued.append((mid, text[:50], why[:40]))
    print(f"RE-QUEUED {len(queued)} venue-parks through the pipeline:")
    for mid, text, why in queued:
        print(f"  {mid}R | {text} | was: {why}")
    if not queued:
        print("  (nothing to recover — the venue-parks are clear)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
