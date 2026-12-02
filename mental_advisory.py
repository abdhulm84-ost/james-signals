"""mental_advisory.py — the MENTAL-MODE advisory lane (never an order).

Scores his playbook's recommendations against EACH outcome, so we know where
the mental mode stands before it influences anything. The playbook (from the
mental-mode review): pre-position -> book the FIRST dip -> re-enter the
pullback -> scale on conviction. Each moment a recommendation fires as an
ADVISORY row (mental_advisory.csv) + a push; the row resolves when the
family's trade books (on_close, hooked at the _lc_finish choke point) or
when his own later words confirm it, and the score compares the
recommendation vs the actual outcome:

  dip-book    right = the close came WORSE than the mark at the advice
              (booking the dip beat holding) — wrong = holding won
  pre-position/right = the position closed green (his pocket was real)
  claim       right = the claimed gains held to a green close
  pullback    right = the re-entry actually came (its own trade is judged
              separately); wrong = the family closed with no re-entry

Run: python mental_advisory.py --score
"""
import csv
import pathlib
import re
import sys
import time

_DEFAULT_CSV = pathlib.Path(__file__).resolve().parent / "mental_advisory.csv"
CSV = _DEFAULT_CSV
COLS = ["ts", "msg_id", "kind", "family", "advisory", "ref", "outcome", "score"]


def _csv_path():
    """D132: the suite writes stay out of the live ledger (the .test.csv
    lane); an explicit CSV override (the tests' temp path) wins."""
    if CSV != _DEFAULT_CSV:
        return CSV
    try:
        if _jp()._is_test_run():
            return CSV.parent / "mental_advisory.test.csv"
    except Exception:
        pass
    return CSV


def _jp():
    import james_pipe as jp          # lazy: the pipe imports THIS module
    return jp


def _family(norm, text):
    jp = _jp()
    inst = (norm or {}).get("instrument") or ""
    if not inst:
        caps = [w for w in re.findall(r"\b[A-Z]{2,5}\b", text or "")
                if w not in jp._TICK_STOP]
        for c in sorted(caps):
            if c in jp.OPT_UNDERLYING_MAP or c in jp._UND_QUOTE:
                inst = c
                break
    try:
        return str(jp._canon_underlying(inst) or inst or "?").upper()
    except Exception:
        return str(inst or "?").upper()


def _ref_mark(family, st):
    """The mark to compare against later: the family's open trade's exit
    mark when the manage loop has one, else its entry."""
    jp = _jp()
    try:
        fam = str(jp._canon_underlying(family) or family).upper()
        for t in (st.get("open") or {}).values():
            if not isinstance(t, dict) or not str(t.get("status", "")).startswith(
                    ("open", "pending")):
                continue
            _ti = str(t.get("opt_underlying") or t.get("instrument") or
                      t.get("symbol") or "").upper()
            try:
                _ti = str(jp._canon_underlying(_ti) or _ti).upper()
            except Exception:
                pass
            if _ti == fam:
                mk = t.get("_exit_mark")
                return float(mk) if mk is not None else t.get("entry")
    except Exception:
        pass
    return None


def _dip_book(t, norm, st):
    """His exit words = the playbook's FIRST-dip booking moment."""
    jp = _jp()
    if not (jp.ACTION_VERB.search(t or "") and
            re.search(r"\b(book|take|gains|trim|cut|exit|close)\b", t or "", re.I)):
        return None
    fam = _family(norm, t)
    ref = _ref_mark(fam, st)
    return ("dip-book", f"fam {fam}: his exit words = the playbook's FIRST-dip "
                        f"booking moment — book now vs hold", ref)


def _pre_position(t, norm, st):
    """His entry words = the playbook's pre-positioning moment."""
    jp = _jp()
    try:
        tl, _f, _c = jp.text_struct(t)
    except Exception:
        tl = []
    if not (tl or jp.entry_language(t or "")):
        return None
    if not jp.ACTION_VERB.search(t or "") and not jp.entry_language(t or ""):
        return None
    # a WAIT is not an entry ("wait for a pull back to enter again" is the
    # pull-back watch, not a pre-position)
    if re.search(r"\bwait(?:ing)?\s+for\b|\bwatch(?:ing)?\s+for\b"
                 r"|\bwill\s+(?:enter|buy|sell)\b", t or "", re.I):
        return None
    fam = _family(norm, t)
    ref = _ref_mark(fam, st)
    return ("pre-position", f"fam {fam}: his entry names the pocket — the "
                            f"playbook pre-positions here", ref)


def _claim(t, norm, st):
    """His %/money claims = the playbook's conviction signal."""
    jp = _jp()
    t = t or ""
    # D223 (2026-12-03): the intent layer is the claim AUTHORITY — the
    # clause-level meaning read ('Take gains, 35% again' = the claim beside
    # the exit; the comma cannot eat it). The grammar path below stays as
    # the fallback — the union, never a loss.
    try:
        from intent_layer import claims_in
        _ic = claims_in(t)
    except Exception:
        _ic = []
    if _ic:
        fam = _family(norm, t)
        ref = _ref_mark(fam, st)
        return ("claim", f"fam {fam}: the intent-layer claim "
                         f"{'; '.join(_ic)} (D223 — the meaning read)", ref)
    m = re.search(r"\+?(\d{1,3})\s*%", t)
    _money = re.search(r"\$\s?([\d,]+(?:\.\d+)?)\s+(?:with|on|in|per\s+contract)\b", t)
    if m or _money:
        if re.search(r"discount|promo\s*code|use\s+promo|%\s*off\b", t, re.I):
            return None                  # D189: a discount % is not a claim
        # D211: the claim FORM ('100% on X') records beside a command; the
        # SIZE form ('trim 80%') is the action. D220 (2026-12-03): the
        # size-form guard must not cross a clause boundary — 'Take gains,
        # 35% again' is a claim, not a size.
        if m and re.search(r"\b(?:trim|cut|size|reduce|add|take|book|close|cover)"
                           r"\w*\b[^.,\n]{0,12}\b" + re.escape(m.group(1))
                           + r"\s*%", t, re.I):
            return None                  # the size form ('trim 80%')
        if m and not re.search(r"\b" + re.escape(m.group(1)) + r"\s*%\s*on\b",
                               t, re.I) and jp.ACTION_VERB.search(t) \
                and not re.search(r"\b" + re.escape(m.group(1)) + r"\s*%\s*"
                                  r"(?:again|down|up|now|so\s*far|as\s*of)\b",
                                  t, re.I):
            return None                  # a command — unless the % is the
                                         # standalone status tail (D220)
        fam = _family(norm, t)
        ref = _ref_mark(fam, st)
        claim = f"+{m.group(1)}%" if m else f"${_money.group(1)}"
        return ("claim", f"fam {fam}: conviction claim {claim} — the "
                         f"playbook reads strength", ref)
    # D211: the qualitative class (the capture gap — no %, no $)
    q = re.search(r"\b(?:made|making|in|nice|big|good)\s+(?:[\w]+\s+){0,2}?"
                  r"(?:gains?|profits?)\b"
                  r"|\b(?:bounce[d]?|drop(?:ped)?|rally(?:ing)?)\s+"
                  r"(?:on|in|with)\b", t, re.I)
    if q and not re.search(r"\b(would|could|might have)\b", t, re.I):
        fam = _family(norm, t)
        ref = _ref_mark(fam, st)
        return ("claim", f"fam {fam}: the qualitative claim "
                         f"'{q.group(0).strip()}' (D211)", ref)
    return None


def _pullback(t, norm, st):
    """His re-entry-on-dip words = the playbook's pull-back watch."""
    if not re.search(r"pull\s*-?\s*back\b.{0,40}\benter\b"
                     r"|\benter\b.{0,40}\bpull\s*-?\s*back\b"
                     r"|\bagain\b.{0,30}\bdip", t or "", re.I):
        return None
    fam = _family(norm, t)
    return ("pullback", f"fam {fam}: the playbook re-enters the pull-back "
                        f"watch armed", None)


DETECTORS = (_dip_book, _pre_position, _claim, _pullback)


def advise(text, norm, msg_id, st):
    """The mental-mode scan — read-only. Returns the rows written."""
    seen = set()
    if _csv_path().exists():
        try:
            for r in csv.DictReader(_csv_path().open(encoding="utf-8")):
                seen.add((r.get("msg_id"), r.get("kind")))
        except Exception:
            pass
    rows = []
    fired_kinds = []
    for det in DETECTORS:
        try:
            hit = det(text, norm, st)
        except Exception:
            hit = None
        if not hit:
            continue
        kind, advisory, ref = hit
        if (str(msg_id), kind) in seen:
            continue                     # the gap-check replays never double
        fired_kinds.append(kind)
        rows.append({"ts": time.strftime("%Y-%m-%d %H:%M:%S"),
                     "msg_id": str(msg_id), "kind": kind,
                     "family": _family(norm, text), "advisory": advisory,
                     "ref": "" if ref is None else str(ref),
                     "outcome": "", "score": "pending"})
    # a real pre-entry resolves the family's pull-back watch: the re-entry
    # came (its own trade is judged on its own row)
    if "pre-position" in fired_kinds:
        _resolve_pullbacks(_family(norm, text), f"re-entered (msg {msg_id})",
                           "right")
    if rows:
        _write(rows)
        try:
            jp = _jp()
            for r in rows:
                jp.push(f"🧠 MENTAL ADVISORY (msg {r['msg_id']}) [{r['kind']}]\n"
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


def _update(pred, outcome, score):
    """Rewrite rows the predicate selects (score still pending)."""
    path = _csv_path()
    if not path.exists():
        return 0
    rows = list(csv.DictReader(path.open(encoding="utf-8")))
    n = 0
    for r in rows:
        if (r.get("score") or "pending") != "pending":
            continue
        if not pred(r):
            continue
        r["outcome"] = outcome
        r["score"] = score
        n += 1
    if n:
        with path.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=COLS)
            w.writeheader()
            for r in rows:
                w.writerow(r)
    return n


def _resolve_pullbacks(family, outcome, score):
    return _update(lambda r: r.get("kind") == "pullback"
                   and r.get("family") == family, outcome, score)


def on_close(t):
    """Resolve the family's pending rows against the trade's OUTCOME.
    Advisory only — wraps its own errors; a failure never touches booking."""
    try:
        jp = _jp()
        fam = str(jp._canon_underlying(
            t.get("opt_underlying") or t.get("instrument") or
            t.get("symbol") or "?") or "?").upper()
        pnl = t.get("pnl")
        pnl = float(pnl) if pnl is not None else 0.0
        try:
            exit_px = float(t.get("exit_price"))
        except (TypeError, ValueError):
            exit_px = None
        direction = str(t.get("direction") or "").lower()
        outcome = f"closed pnl {pnl:+.0f}"
        if exit_px is not None:
            outcome += f" @ {exit_px:.2f}"
        # a never-filled cancel has NO position to score against — the rows
        # resolve as 'moot' (except the pullback watch, which stays armed:
        # his re-entry words can still come, e.g. msg 4775's own "wait for
        # pull back to enter Shorts again")
        _note = str(t.get("fill_note") or "")
        _cancelled = "CANCELLED unfilled" in _note or (
            pnl == 0.0 and exit_px == 0.0 and t.get("entry") not in (None, 0))

        def _resolve(r):
            kind = r.get("kind")
            if kind == "pullback":
                return None            # the watch stays armed — never resolve
            if _cancelled:
                return "entry cancelled — never filled (no position)", "moot"
            ref = r.get("ref") or ""
            if kind == "dip-book" and ref and exit_px is not None:
                try:
                    rf = float(ref)
                except (TypeError, ValueError):
                    rf = None
                if rf is not None:
                    # booking at the advisory mark beats the close when the
                    # close came WORSE for us: a short spread closes worse at
                    # a HIGHER buy-back; a long closes worse at a LOWER sale
                    beat = (exit_px > rf) if direction.startswith("s") \
                        else (exit_px < rf)
                    return outcome + f" vs ref {rf:g}", ("right" if beat
                                                         else "wrong")
            # claim / pre-position / dip-book without a usable mark:
            # the outcome class is the green close
            return outcome, ("right" if pnl > 0 else
                             ("flat" if pnl == 0 else "wrong"))

        # rewrite with per-row outcome/score
        path = _csv_path()
        if path.exists():
            rows = list(csv.DictReader(path.open(encoding="utf-8")))
            n = 0
            for r in rows:
                if (r.get("score") or "pending") != "pending":
                    continue
                if r.get("family") != fam:
                    continue
                _res = _resolve(r)
                if _res is None:
                    continue
                r["outcome"], r["score"] = _res
                n += 1
            if n:
                with path.open("w", newline="", encoding="utf-8") as f:
                    w = csv.DictWriter(f, fieldnames=COLS)
                    w.writeheader()
                    for r in rows:
                        w.writerow(r)
                log = jp.log
                log(f"mental advisory: {n} rows resolved on {t.get('id')} "
                    f"({fam}) — {outcome}")
        return n
    except Exception:
        return 0


def score():
    """The tally: where the mental mode stands."""
    if not _csv_path().exists():
        print("no advisories yet")
        return
    rows = list(csv.DictReader(_csv_path().open(encoding="utf-8")))
    tally = {}
    for r in rows:
        k = r.get("score") or "pending"
        tally[k] = tally.get(k, 0) + 1
    print(f"MENTAL-MODE scorecard — {len(rows)} advisories")
    for k in sorted(tally):
        print(f"  {k:<10} {tally[k]}")
    for r in rows:
        print(f"  [{r.get('score')}] {r.get('msg_id')} {r.get('kind')} | "
              f"{r.get('family')} | {(r.get('outcome') or '')[:44]}")


if __name__ == "__main__":
    if "--score" in sys.argv:
        score()
    else:
        print(__doc__)
