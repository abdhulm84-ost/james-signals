"""b2_advisory.py — the B2 ADVISORY lane (never an order).

Fills the gaps where James's instruction is unclear, missing, or typo'd —
the exact classes the Friday audit found:
  (a) the expiry conflict — the image date vs the text date (TL4702/TL4711)
  (b) the shorthand pair — "20/40" naming a book row (msg 4710)
  (c) the bare status claim — "80%" with a position shot (msg 4751)
  (d) the portfolio snapshot — his book rows with no signal (MISS-7280)

Each fires an ADVISORY note (Saved Messages) + a scoreable row in
b2_advisory.csv; the score = "how many going in the right direction"
(reviewed against his trades/the tape; --score prints the tally).

READ-ONLY by construction: the lane never places or closes anything, the
pipe calls advise() inside a try/except, and a B2 failure can never touch
the flow. B2 is a SEPARATE build — the main flow is untouched.

Run: python b2_advisory.py --score
"""
import csv
import pathlib
import re
import sys
import time

_DEFAULT_CSV = pathlib.Path(__file__).resolve().parent / "b2_advisory.csv"
CSV = _DEFAULT_CSV
COLS = ["ts", "msg_id", "kind", "advisory", "direction", "score", "outcome"]


def _csv_path():
    """D132: the suite writes stay out of the live ledger (the .test.csv
    lane); an explicit CSV override (the tests' temp path) wins."""
    if CSV != _DEFAULT_CSV:
        return CSV
    try:
        if _jp()._is_test_run():
            return CSV.parent / "b2_advisory.test.csv"
    except Exception:
        pass
    return CSV


def _jp():
    import james_pipe as jp          # lazy: the pipe imports THIS module
    return jp


def _expiry_conflict(t, norm):
    """(a) the text date vs the image-card date — the text wins (D179)."""
    jp = _jp()
    if not jp._DATE_STATED.search(t or ""):
        return None
    tx = jp._signal_expiry(None, t, asof=None)
    img = str((norm or {}).get("expiry") or "")[:10]
    if not tx or not img or str(tx)[:10] == img:
        return None
    return ("expiry-conflict",
            f"the text says {str(tx)[:10]}; the image card says {img} — the "
            f"TEXT date is the intent (the D179 rule; the image date is a "
            f"guess or stale)",
            f"text {str(tx)[:10]}")


def _shorthand(t, norm):
    """(b) '20/40' naming a book row's last-two-digits (not an M/D date)."""
    m = re.search(r"\b(\d{2})\s*/\s*(\d{2})\b", t or "")
    if not m:
        return None
    a, b = int(m.group(1)), int(m.group(2))
    if 1 <= a <= 12 and 1 <= b <= 31:
        return None                      # an M/D date, not a strike pair
    strikes = (norm or {}).get("img_strikes") or []
    ends = {f"{int(float(s)) % 100:02d}" for s in strikes}
    if m.group(1) in ends and m.group(2) in ends:
        desc = "/".join(f"{float(s):g}" for s in strikes)
        return ("shorthand-pair",
                f"{m.group(0)} resolves to the shot's {desc} (the "
                f"last-two-digits match)",
                desc)
    return ("shorthand-pair",
            f"{m.group(0)} is an unresolved shorthand — a pair resolves only "
            f"against a book row's last-two-digits",
            "unresolved")


def _claim_status(t, norm):
    """(c) a bare '% on X' with no command — a status, not an instruction."""
    jp = _jp()
    t = t or ""
    # D223 (2026-12-03): the intent layer is the claim AUTHORITY — the
    # clause-level meaning read; the grammar path below stays the fallback.
    try:
        from intent_layer import claims_in
        _ic = claims_in(t)
    except Exception:
        _ic = []
    if _ic:
        return ("claim-status",
                f"the intent-layer claim {'; '.join(_ic)} (D223) — a status; "
                f"the score resolves against the tape",
                f"claim {'; '.join(_ic)}")
    m = re.search(r"\b(\d{1,3})\s*%", t)
    if m:
        # D211 (2026-12-02): the claim FORM ('100% on X') records even
        # beside a command ("100% on IWM Puts, Pl book gains"); the SIZE
        # form ('trim 80%') is the action, not a claim.
        # the SIZE form ('trim 80%') = the action verb sits RIGHT BEFORE
        # the %; the claim form ('100% on X') is bare before it.
        if re.search(r"\b(?:trim|cut|size|reduce|add|take|book|close|cover)"
                     r"\w*\b[^.,\n]{0,12}\b" + re.escape(m.group(1))
                     + r"\s*%", t, re.I):
            return None                  # the size form beside a command
        if not re.search(r"\b" + re.escape(m.group(1)) + r"\s*%\s*on\b", t, re.I) \
                and jp.ACTION_VERB.search(t) \
                and not re.search(r"\b" + re.escape(m.group(1)) + r"\s*%\s*"
                                  r"(?:again|down|up|now|so\s*far|as\s*of)\b",
                                  t, re.I):
            return None                  # a command, not a claim — unless the
                                         # % is the standalone status (D220)
        # D189 (2026-11-30): a DISCOUNT % is not a trade claim (the promo).
        if re.search(r"discount|promo\s*code|use\s+promo|%\s*off\b", t, re.I):
            return None
        return ("claim-status",
                f"the claim +{m.group(1)}% — a status; the score resolves "
                f"against the tape (the claims ledger)",
                f"claim +{m.group(1)}%")
    # D211: the QUALITATIVE class (the capture gap — no %, no $): the
    # "Nice drop on it" / "in nice gains" / "Big bounce on X" claims.
    q = re.search(r"\b(?:made|making|in|nice|big|good)\s+(?:[\w]+\s+){0,2}?"
                  r"(?:gains?|profits?)\b"
                  r"|\b(?:bounce[d]?|drop(?:ped)?|rally(?:ing)?)\s+"
                  r"(?:on|in|with)\b", t, re.I)
    if q and not re.search(r"\b(would|could|might have)\b", t, re.I):
        return ("claim-status",
                f"the qualitative claim: '{q.group(0).strip()}' — the D211 "
                f"capture (the score resolves against the price outcome)",
                f"claim {q.group(0).strip()}")
    return None


def _snapshot(t, norm):
    """(d) his portfolio rows ('portfolio row ... pnl N') — the copy
    candidate class; the score tracks whether the green rows keep winning."""
    painted = (norm or {}).get("message_on_image") or ""
    m = re.search(r"portfolio row\s+(.+?)\s+exp\s+(\S+)\s+pnl\s+(-?[\d.]+)",
                  painted, re.I)
    if not m:
        return None
    struct, exp, pnl = m.group(1).strip(), m.group(2), float(m.group(3))
    flag = "GREEN" if pnl >= 0 else "RED"
    return ("snapshot",
            f"his book: {struct} exp {exp} — pnl {pnl:+.0f} ({flag}) — the "
            f"copy-candidate class; the score tracks whether the green rows "
            f"keep winning",
            f"{struct} {flag} {pnl:+.0f}")


DETECTORS = (_expiry_conflict, _shorthand, _claim_status, _snapshot)


def advise(text, norm, msg_id, st):
    """The advisory scan — read-only. Returns the rows written."""
    seen = set()
    if _csv_path().exists():
        try:
            for r in csv.DictReader(_csv_path().open(encoding="utf-8")):
                seen.add((r.get("msg_id"), r.get("kind")))
        except Exception:
            pass
    rows = []
    for det in DETECTORS:
        try:
            hit = det(text, norm)
        except Exception:
            hit = None
        if not hit:
            continue
        kind, advisory, direction = hit
        if (str(msg_id), kind) in seen:
            continue                     # the gap-check replays never double
        rows.append({"ts": time.strftime("%Y-%m-%d %H:%M:%S"),
                     "msg_id": str(msg_id), "kind": kind,
                     "advisory": advisory, "direction": direction,
                     "score": "pending", "outcome": ""})
    if rows:
        _write(rows)
        try:
            jp = _jp()
            for r in rows:
                jp.push(f"🧭 B2 ADVISORY (msg {r['msg_id']}) [{r['kind']}]\n"
                        f"{r['advisory']}\nscore: pending — advisory-only, "
                        f"it never orders.",
                        {"alerts_today": 0, "alerts_date": jp.today(),
                         "push_recent": {}})
        except Exception:
            pass
    return rows


def _write(rows):
    path = _csv_path()
    new = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        if new:
            w.writeheader()
        for r in rows:
            w.writerow(r)


def score():
    """The tally: how many advisories went in the right direction."""
    if not _csv_path().exists():
        print("no advisories yet")
        return
    rows = list(csv.DictReader(_csv_path().open(encoding="utf-8")))
    tally = {}
    for r in rows:
        k = r.get("score") or "pending"
        tally[k] = tally.get(k, 0) + 1
    print(f"B2 scorecard — {len(rows)} advisories")
    for k in sorted(tally):
        print(f"  {k:<10} {tally[k]}")
    for r in rows:
        print(f"  [{r.get('score')}] {r.get('msg_id')} {r.get('kind')} | "
              f"{r.get('direction')} | {(r.get('outcome') or '')[:40]}")


if __name__ == "__main__":
    if "--score" in sys.argv:
        score()
    else:
        print(__doc__)
