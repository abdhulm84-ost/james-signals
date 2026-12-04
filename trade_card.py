"""trade_card.py — the canonical trade card (the trading-as-a-service view).

User 2026-12-04: "every format should be translated to
'Sell X n Buy Y n collect $N for <date>' — if a field is missing it is
blank and once we get it later that fills; once complete it pushes into
trade... cant trade then park with reason."

One card per message: the canonical form + the field provenance + the
lifecycle status. The provenance:
    [S]  the stated      his words — the law (the D232)
    [D]  derived         filled from the external sources (the ticket
                         images, the text-twin, the day snap, the LSE tape)
    [H]  house           the synthesized default (the rebase rule)
    [TD] tape-derived    blank, awaiting the LSE / the flow subscription
The status: PARSED -> COMPLETE -> TRADED / PARKED (the reason named) ->
EXITED -> SCORED. The card is the record the system tracks, analyses and
executes from.
"""
import re


def build_card(norm, text=None, status="PARSED", reason=""):
    """The canonical card from the parsed norm. The blanks are explicit."""
    sp = norm.get("spread") or {}
    legs = sp.get("legs") or norm.get("legs") or []
    leg_txt = " / ".join(
        f"{('Sell' if str(l.get('action', '')).lower().startswith('s') else 'Buy')} "
        f"{float(l.get('strike')):g}{str(l.get('right') or 'c')[:1].upper()}"
        for l in legs) if legs else ""
    credit = norm.get("entry") or sp.get("net")
    expiry = norm.get("expiry")
    targets = norm.get("targets")
    stop = norm.get("stop")
    card = {
        "msg_id": norm.get("msg_id"),
        "status": status,
        "legs": leg_txt or None,
        "legs_src": "S" if leg_txt else "",
        "credit": credit,
        "credit_src": "S" if credit is not None else "",
        "expiry": str(expiry)[:10] if expiry else None,
        "expiry_src": "S" if norm.get("expiry") and not norm.get("expiry_guessed")
                     else ("D" if expiry else "TD"),
        "targets": targets,
        "targets_src": "S" if targets else "",
        "stop": stop,
        "stop_src": ("S" if (stop and norm.get("_levels_stated"))
                     else ("H" if stop else "")),
        "qty": norm.get("qty"),
        "qty_src": "S" if norm.get("qty") else "H",
        "tape": "TD->D",              # the LSE tape: derived at every mark
        "flow": "TD",                 # the whales/OPRA sub: pending
        "reason": reason or "",
    }
    missing = [k for k in ("legs", "credit", "expiry") if not card.get(k)]
    card["missing"] = missing
    if missing and status == "PARSED":
        card["status"] = "INCOMPLETE"
    elif not missing and status == "PARSED":
        card["status"] = "COMPLETE"
    return card


def card_text(card):
    """The one-line canonical form — the user's template."""
    legs = (card.get("legs") or "—").replace(" / ", " n ")
    cr = card.get("credit")
    exp = card.get("expiry") or "BLANK"
    return (f"{legs} n collect ${cr if cr is not None else '—'} "
            f"for {exp}  [{card.get('status')}]"
            + (f"  missing: {','.join(card['missing'])}" if card.get("missing")
               else "")
            + (f"  — {card['reason']}" if card.get("reason") else ""))


def record_card(jp_module, norm, text=None, status="PARSED", reason=""):
    """The card row into the ledger — the audit trail of the lifecycle."""
    try:
        card = build_card(norm, text, status, reason)
        jp_module.ledger_row({**norm, "event": "CARD",
                              "msg_id": norm.get("msg_id"),
                              "reason": card_text(card),
                              "raw": (text or "")[:80]})
        return card
    except Exception:
        return None
