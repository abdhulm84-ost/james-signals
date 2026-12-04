"""intent_layer.py — the meaning-based claim read (D223).

The user 2026-12-03: "we should understand his pattern, not the grammar."
The grammar detectors (D211/D220) decided claims by regex shape and the
comma defeated them ('Take gains, 35% again' read as a SIZE). This layer
reads at the CLAUSE level: the message splits on his actual punctuation
and idiom (' n ' = and), each clause is judged by what it SAYS — a claim
is a claim ('35% again', '$350 per contract', 'made gains', 'we collected
around $750') and an entry is an entry ('collect $880 to $890 for today'
rides inside a Sell/Buy command). The claim lane takes this as the
authority and keeps the grammar detectors as the fallback — the union,
never a loss.

Scope note: the EXIT engine (exit_command_wins — the D209-class safety
path) is untouched; this layer captures the claims/status beside whatever
the exit engine decides, exactly as the user's 'understand the pattern'
asks.

Run: python intent_layer.py "Take gains, 35% again"
"""
import re
import sys

# his clause separators: punctuation, the comma, and his 'n' / 'and'
_CLAUSE_SPLIT = re.compile(r"[.;!?\n]+|,\s*|\s+n\s+|\s+and\s+", re.I)

# the size action ('trim 80%') = the verb leading its own clause
_SIZE_VERB = re.compile(
    r"^(?:i\s+)?(?:should\s+|will\s+|pls?\s+)?"
    r"(?:trim|cut|size|reduce|add|take|book|close|cover|sell|buy)\w*\b",
    re.I)

# the money claim: '$350 per contract' / 'nearly 4.5K' / '$2,000'
_MONEY = re.compile(
        r"[$][ ]?([0-9,]+(?:[.][0-9]+)?)\s*(?:per\s+contract|/\s+contract)?",
        re.I)
_KBAR = re.compile(r"(?:nearly[ ]+)?([0-9,.]+)[ ]*[kK][+]?", re.I)

# the gains language (the qualitative class, D211)
_QUAL = re.compile(
    r"\b(?:made|making|won|winning|collected|collecting|booked|booking|taking|cashed|cashing|in|nice|big|good|great)\s+"
    r"(?:[\w]+\s+){0,2}?(?:gains?|profits?|money)\b", re.I)

# the past/report tense: the claim of a result ('we collected around $750')
_REPORT = re.compile(r"\b(?:we|they|it|just)?\s*(?:collected|collecting|made|making|won|winning|"
                     r"booked|booking|taking|cashed|cashing|closed)\b", re.I)

# the entry-credit statement rides in a command ('collect $880 for today')
_ENTRY_CMD = re.compile(r"\b(?:collect|credit)\b", re.I)

_DISCOUNT = re.compile(r"discount|promo|%\s*off\b", re.I)
_PCT = re.compile(r"\+?(\d{1,3})\s*%")


def split_clauses(text):
    """His real clause shapes: punctuation, the comma, and ' n '/' and '.
    D239: the sentence-dot must not cut decimals ('4.5K' -> '4'/'5K' lost
    the claim) — digit.digit is protected through the split."""
    t = text or ""
    prot = []
    for i, ch in enumerate(t):
        if ch == '.' and i > 0 and i + 1 < len(t)                 and t[i - 1].isdigit() and t[i + 1].isdigit():
            prot.append(chr(0))
        else:
            prot.append(ch)
    out = []
    for c in _CLAUSE_SPLIT.split("".join(prot)):
        c = (c or "").strip().replace(chr(0), '.')
        if c:
            out.append(c)
    return out


def clause_claims(c):
    """The claims one clause states — by meaning, not punctuation."""
    c = (c or "").strip()
    if not c or _DISCOUNT.search(c):
        return []
    if any(w in c.lower() for w in ("would have", "could have", "might have")):
        return []          # the counterfactual is not a claim (D211)
    claims = []
    m = _PCT.search(c)
    if m:
        # 'trim 80%' = the size action leading its own clause
        if not _SIZE_VERB.match(c):
            claims.append(f"+{m.group(1)}%")
    mo = _MONEY.search(c)
    if mo:
        val = mo.group(1) or mo.group(2)
        # the bare 'collect $N' command clause is the entry credit, not a
        # claim — the REPORT tense or the per-contract/K form makes it one
        if _REPORT.search(c) or mo.group(0).lower().find("per contract") >= 0 \
                or mo.group(0).lower().find("nearly") >= 0 \
                or not _ENTRY_CMD.search(c):
            claims.append(f"${val}")
    if not mo:
        mk = _KBAR.search(c)
        if mk and (mk.group(0).endswith("+")
                   or "nearly" in mk.group(0).lower()
                   or _REPORT.search(c)
                   or not _ENTRY_CMD.search(c)):
            kval = mk.group(1)
            claims.append(f"+${kval}K" if mk.group(0).endswith("+") else f"${kval}K")
    if not claims and _QUAL.search(c):
        claims.append(f"qualitative: {c[:40]}")
    # D233 (2026-12-04, user "fix this one"): the 'target done' status
    # claim ('1st target done✅', 'T1 done') is a claim — his level hit.
    if not claims and re.search(
            r"(?:target|t[p]?\s?[0-9]|tp[0-9])\s*(?:is\s+)?done", c, re.I):
        claims.append(f"target-done: {c[:32]}")
    # D241: the modal intent (we can book gains ...) is a CLAIM
    # per the D238 tear-rule — never an exit (the can-guard).
    if not claims and re.search(
            r"\b(?:can|could|will|shall)\s+(?:book|take|trim|cut|close|exit)"
            r"\b[^.;!?]*\bgains?\b", c, re.I):
        claims.append(f"intent: {c[:36]}")
    return claims


def claims_in(text):
    """The message's claims — the clause union, deduped, in order."""
    seen, out = set(), []
    for c in split_clauses(text):
        for cl in clause_claims(c):
            if cl not in seen:
                seen.add(cl)
                out.append(cl)
    return out


def intent_of(text):
    """The message's full intent composition (the audit trail): the exit
    clause, the entry clause, the claims. Read-only — never orders."""
    from james_pipe import exit_command_wins, entry_language  # lazy
    intents = []
    for c in split_clauses(text):
        if exit_command_wins(c):
            intents.append("exit")
        elif entry_language(c):
            intents.append("entry")
    intents.extend(f"claim {c}" for c in claims_in(text))
    return intents


if __name__ == "__main__":
    t = " ".join(sys.argv[1:]) or "Take gains, 35% again"
    print("clauses :", split_clauses(t))
    print("claims  :", claims_in(t))
    try:
        print("intent  :", intent_of(t))
    except Exception as e:
        print("intent  :", f"(unavailable: {type(e).__name__})")
