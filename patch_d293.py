# -*- coding: utf-8 -*-
"""patch_d293.py — D299: the reprice must never re-enter over a fill.

The META 12-07 double entry (the user: "why double entries... we are fine
until alpaca integration"): the fill was invisible, the D257 judge saw a
"resting" entry and did cancel + re-enter — a second buy over a filled
order. The fill-reads work since D262/D293, but the reprice path still
cancels and overwrites the order id with NO post-cancel fill re-verify
(the D173 rule). A filled order is BOOKED, never re-entered.

Also reverts the sizing to the user's 1-lot rule (2026-12-11: "we made 3
instead 1 lot as you were confident doing so") — the 3-lot ceiling
multiplied every execution bug. Back to 1 until the venue-truth guard is
silent through the proof period; the user's word restores 3.
"""
import ast
import json
import pathlib

HERE = pathlib.Path(__file__).parent
P = HERE / "james_pipe.py"
src = P.read_text(encoding="utf-8")
orig = src

ANCHOR = '''    try:
        if t.get("order_id"):
            _TRADIER().cancel(t.get("order_id"))
    except Exception as e:
        log(f"D257 stale cancel {t.get('order_id')}: {e}")'''

REPL = '''    try:
        if t.get("order_id"):
            _venue_exec(t).cancel(t.get("order_id"))
            # D299 (2026-12-11): verify the fill AFTER the cancel — the
            # double-entry class (META 12-07: an invisible fill + this
            # reprice = two buys for one call). A filled order is BOOKED,
            # never re-entered (the D173 rule on the reprice path).
            try:
                _sf, _pf = _tradier_close_status(t.get("order_id"))
            except Exception:
                _sf, _pf = None, None
            if _st_is_filled(_sf) and _pf:
                try:
                    rebase_levels(t, abs(float(_pf)))
                except Exception:
                    pass
                t["status"] = "open_tradier"
                t["fill_note"] = (f"fill found at the reprice cancel (D299) "
                                  f"@ {float(_pf):g} — booked, no re-entry")
                ledger_row({**t, "event": "ORDER", "reason": t["fill_note"]})
                log(f"D299 {t.get('id')}: reprice found a FILL — booked, "
                    f"no re-entry")
                try:
                    _place_tpo(t, st)
                except Exception:
                    pass
                save_state(st)
                return
    except Exception as e:
        log(f"D257 stale cancel {t.get('order_id')}: {e}")'''

n = src.count(ANCHOR)
assert n == 1, f"reprice anchor count {n} != 1"
src = src.replace(ANCHOR, REPL, 1)
print("OK  D299 reprice verify-before-re-entry")
ast.parse(src)
P.write_text(src, encoding="utf-8")
print(f"WROTE {P}  ({len(src) - len(orig):+d} chars)")

# ---- the sizing revert (config.json: 3 -> 1 lots, the user's rule)
cfg_p = HERE / "config.json"
cfg = json.loads(cfg_p.read_text(encoding="utf-8"))
before = (cfg.get("lots_per_trade"), cfg.get("max_qty"))
cfg["lots_per_trade"] = 1
cfg["max_qty"] = 1
tmp = cfg_p.with_suffix(".json.tmp")
tmp.write_text(json.dumps(cfg, indent=1), encoding="utf-8")
tmp.replace(cfg_p)
print(f"OK  sizing reverted 3->1 lots (was lots={before[0]} max_qty={before[1]})")
