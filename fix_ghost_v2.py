#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Patch to fix ghost positions: move open_tradier status to AFTER fill verification"""

import pathlib

P = pathlib.Path(__file__).parent / "james_pipe.py"
src = P.read_text(encoding="utf-8")

# Fix 1: Single-leg placement (open_option_trade) - around line 2708
old_single = '''        ex = _TRADIER().place(_rec)
        if ex.ok:
            t["order_id"], t["status"] = ex.order_id, "open_tradier"
            _place_tpo(t, st)
            t["fill_note"] = ex.reason
            log(f"opt TRADIER {qty}x {opt_id} order {ex.order_id}")
            # FILL VERIFICATION: acceptance is not a fill (AEHR was rejected and
            # the book still showed it open for hours)
            time.sleep(3)
            st_o, fill = _tradier_close_status(ex.order_id)
            su = (st_o or "").upper()
            if _st_is_filled(su):
                _sig_e = t.get("entry")      # D139: signal, before rebase overwrites
                rebase_levels(t, fill)
                t["fill_note"] = ex.reason + (f" | filled @ {fill}" if fill else "")
                _warn_entry_fill(t, fill, _sig_e, st)
            elif any(x in su for x in ("REJECT", "CANCEL", "EXPIRED", "FAILED")):
                t["status"], t["pnl"] = "closed", 0.0
                t["fill_note"] = f"entry order {su} - no position"
                log(f"opt entry terminal at placement: {su}")
            else:
                t["status"] = "pending"      # resting: manage polls/cancels
        else:
            t["status"], t["fill_note"] = "order_failed", ex.reason'''

new_single = '''        ex = _TRADIER().place(_rec)
        if ex.ok:
            # D329 (2026-12-12): FIX GHOST POSITIONS - set status to pending_entry on placement,
            # then verify fill before marking open_tradier (fixes ghost positions where
            # order placed but never filled, leaving book in open_tradier with no venue position)
            t["order_id"] = ex.order_id
            t["status"] = "pending_entry"
            t["fill_note"] = ex.reason
            log(f"opt TRADIER {qty}x {opt_id} order {ex.order_id}")
            # FILL VERIFICATION: acceptance is not a fill - verify before marking open
            time.sleep(3)
            st_o, fill = _tradier_close_status(ex.order_id)
            su = (st_o or "").upper()
            if _st_is_filled(su):
                _sig_e = t.get("entry")      # D139: signal, before rebase overwrites
                rebase_levels(t, fill)
                t["status"] = "open_tradier"
                t["fill_note"] = ex.reason + (f" | filled @ {fill}" if fill else "")
                _warn_entry_fill(t, fill, _sig_e, st)
                _place_tpo(t, st)
            elif any(x in su for x in ("REJECT", "CANCEL", "EXPIRED", "FAILED")):
                t["status"], t["pnl"] = "closed", 0.0
                t["fill_note"] = f"entry order {su} - no position"
                log(f"opt entry terminal at placement: {su}")
            else:
                t["status"] = "pending_entry"      # resting: manage polls/cancels
        else:
            t["status"], t["fill_note"] = "order_failed", ex.reason'''

# Fix 2: Multileg placement (open_multileg_tradier)
# Find the multileg placement section - it's the one with "ex = _TRADIER().place(rec)" 
# that comes after the add_target handling
multileg_start = src.find('t["order_id"], t["status"] = ex.order_id, "open_tradier"')
# Find the second occurrence (the first is single-leg at ~2708, second is multileg)
first = src.find('t["order_id"], t["status"] = ex.order_id, "open_tradier"')
second = src.find('t["order_id"], t["status"] = ex.order_id, "open_tradier"', first + 1)

if second > 0:
    # Get the context around it to verify it's the multileg section
    context = src[second-500:second+1500]
    print("Multileg context:")
    print(context[:2000])
else:
    print("Second occurrence not found")

# Let's also check what comes before the pattern to understand the structure
idx = src.find('t["order_id"], t["status"] = ex.order_id, "open_tradier"')
print(f"First at: {idx}")
# Get context before
print(src[idx-500:idx+1000])
