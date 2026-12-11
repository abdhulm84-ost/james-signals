#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Patch to fix ghost positions: move open_tradier status to AFTER fill verification"""

import pathlib

P = pathlib.Path(__file__).parent / "james_pipe.py"
src = P.read_text(encoding="utf-8")

# Fix 1: Single-leg placement (open_option_trade) - lines 2706-2728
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
                t["fill_note"] = f"entry order {su} — no position"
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
                t["fill_note"] = f"entry order {su} — no position"
                log(f"opt entry terminal at placement: {su}")
            else:
                t["status"] = "pending_entry"      # resting: manage polls/cancels
        else:
            t["status"], t["fill_note"] = "order_failed", ex.reason'''

# Fix 2: Multileg placement (open_multileg_tradier)
# Find the exact multileg placement block
multileg_old = '''            tid = f"TL{msg_id}"
            _ml_legs = [(l.strike, l.right, l.action) for l in legs]
            # D82: a credit spread with no stated stop gets one at the same
            # convention as the single-leg path (1.4x credit), so the manage
            # loop's stop block actually runs instead of being skipped.
            _ml_stop = synth_spread_stop(_ml_legs, rec.credit)
            # D248: the hold-to-level class gets NO synthesized stop —
            # the real-spot persistent break / his words / the level / the
            # bell are the exits (the mark-stop is the wrong-trade engine).
            _d248 = _d248_class(expiry, _ml_legs,
                                stated_stop=bool(norm.get("_levels_stated")
                                                 or norm.get("stop")))
            if _d248:
                _ml_stop = None
            st.setdefault("open", {})[tid] = {
                "id": tid, "msg_id": msg_id, "instrument": under,
                "direction": dirn, "entry": rec.credit, "qty": qty,
                "expiry": expiry, "status": "open_tradier", "executor": "tradier",
                "venue": getattr(_TRADIER(), "venue", "tradier"),
                "order_id": ex.order_id, "k": 1.0,
                "legs": _ml_legs,
                "replica_of": norm.get("replica_of"),
                "structure": "fly" if len(legs) >= 4 else "vertical",
                "opened": now(), "fill_note": ex.reason, "pnl": None,'''

multileg_new = '''            tid = f"TL{msg_id}"
            _ml_legs = [(l.strike, l.right, l.action) for l in legs]
            # D82: a credit spread with no stated stop gets one at the same
            # convention as the single-leg path (1.4x credit), so the manage
            # loop's stop block actually runs instead of being skipped.
            _ml_stop = synth_spread_stop(_ml_legs, rec.credit)
            # D248: the hold-to-level class gets NO synthesized stop —
            # the real-spot persistent break / his words / the level / the
            # bell are the exits (the mark-stop is the wrong-trade engine).
            _d248 = _d248_class(expiry, _ml_legs,
                                stated_stop=bool(norm.get("_levels_stated")
                                                 or norm.get("stop")))
            if _d248:
                _ml_stop = None
            # D329 (2026-12-12): FIX GHOST POSITIONS - set status to pending_entry on placement,
            # then verify fill before marking open_tradier (same as open_option_trade pattern)
            t_status = "pending_entry"
            t_fill_note = ex.reason
            t_order_id = ex.order_id
            log(f"opt TRADIER {qty}x {opt_id} order {ex.order_id}")
            # FILL VERIFICATION: acceptance is not a fill - verify before marking open
            time.sleep(3)
            st_o, fill = _tradier_close_status(ex.order_id)
            su = (st_o or "").upper()
            if _st_is_filled(su):
                _sig_e = t.get("entry")      # D139: signal, before rebase overwrites
                rebase_levels(t, fill)
                t_status = "open_tradier"
                t_fill_note = ex.reason + (f" | filled @ {fill}" if fill else "")
                _warn_entry_fill(t, fill, _sig_e, st)
                _place_tpo(t, st)
            elif any(x in su for x in ("REJECT", "CANCEL", "EXPIRED", "FAILED")):
                t_status = "closed"
                t_fill_note = f"entry order {su} - no position"
                log(f"opt entry terminal at placement: {su}")
                save_state(st)
            else:
                t_status = "pending_entry"      # resting: manage polls/cancels
                save_state(st)
            _place_tpo(t, st)
            st.setdefault("open", {})[tid] = {
                "id": tid, "msg_id": msg_id, "instrument": under,
                "direction": dirn, "entry": rec.credit, "qty": qty,
                "expiry": expiry, "status": t_status, "executor": "tradier",
                "venue": getattr(_TRADIER(), "venue", "tradier"),
                "order_id": t_order_id, "k": 1.0,
                "legs": _ml_legs,
                "replica_of": norm.get("replica_of"),
                "structure": "fly" if len(legs) >= 4 else "vertical",
                "opened": now(), "fill_note": t_fill_note, "pnl": None,'''

src = pathlib.Path("james_pipe.py").read_text(encoding="utf-8")

# Apply single-leg fix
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
                t["fill_note"] = f"entry order {su} — no position"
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
                t["fill_note"] = f"entry order {su} — no position"
                log(f"opt entry terminal at placement: {su}")
            else:
                t["status"] = "pending_entry"      # resting: manage polls/cancels
        else:
            t["status"], t["fill_note"] = "order_failed", ex.reason'''

# Apply fixes
src = pathlib.Path("james_pipe.py").read_text(encoding="utf-8")

# Single-leg fix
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
                t["fill_note"] = f"entry order {su} — no position"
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
                t["fill_note"] = f"entry order {su} — no position"
                log(f"opt entry terminal at placement: {su}")
            else:
                t["status"] = "pending_entry"      # resting: manage polls/cancels
        else:
            t["status"], t["fill_note"] = "order_failed", ex.reason'''

# Apply fixes
src = pathlib.Path("james_pipe.py").read_text(encoding="utf-8")

# Single-leg fix
if src.count(old_single) == 1:
    src = src.replace(old_single, new_single, 1)
    print("SINGLE-LEG FIX APPLIED")
else:
    print(f"Single-leg count: {src.count(old_single)}")
    # Find the exact text
    idx = src.find('t["order_id"], t["status"] = ex.order_id, "open_tradier"')
    if idx > 0:
        print(f"Found at {idx}")
        print(src[idx:idx+500])
    exit(1)

# Multileg fix - find the exact block
multileg_old = '''            st.setdefault("open", {})[tid] = {
                "id": tid, "msg_id": msg_id, "instrument": under,
                "direction": dirn, "entry": rec.credit, "qty": qty,
                "expiry": expiry, "status": "open_tradier", "executor": "tradier",
                "venue": getattr(_TRADIER(), "venue", "tradier"),
                "order_id": ex.order_id, "k": 1.0,
                "legs": _ml_legs,
                "replica_of": norm.get("replica_of"),
                "structure": "fly" if len(legs) >= 4 else "vertical",
                "opened": now(), "fill_note": ex.reason, "pnl": None,'''

multileg_new = '''            tid = f"TL{msg_id}"
            _ml_legs = [(l.strike, l.right, l.action) for l in legs]
            # D82: a credit spread with no stated stop gets one at the same
            # convention as the single-leg path (1.4x credit), so the manage
            # loop's stop block actually runs instead of being skipped.
            _ml_stop = synth_spread_stop(_ml_legs, rec.credit)
            # D248: the hold-to-level class gets NO synthesized stop —
            # the real-spot persistent break / his words / the level / the
            # bell are the exits (the mark-stop is the wrong-trade engine).
            _d248 = _d248_class(expiry, _ml_legs,
                                stated_stop=bool(norm.get("_levels_stated")
                                                 or norm.get("stop")))
            if _d248:
                _ml_stop = None
            # D329 (2026-12-12): FIX GHOST POSITIONS - set status to pending_entry on placement,
            # then verify fill before marking open_tradier (same as open_option_trade pattern)
            t_status = "pending_entry"
            t_fill_note = ex.reason
            t_order_id = ex.order_id
            log(f"opt TRADIER {qty}x {opt_id} order {ex.order_id}")
            # FILL VERIFICATION: acceptance is not a fill - verify before marking open
            time.sleep(3)
            st_o, fill = _tradier_close_status(ex.order_id)
            su = (st_o or "").upper()
            if _st_is_filled(su):
                _sig_e = t.get("entry")      # D139: signal, before rebase overwrites
                rebase_levels(t, fill)
                t_status = "open_tradier"
                t_fill_note = ex.reason + (f" | filled @ {fill}" if fill else "")
                _warn_entry_fill(t, fill, _sig_e, st)
                _place_tpo(t, st)
            elif any(x in su for x in ("REJECT", "CANCEL", "EXPIRED", "FAILED")):
                t_status = "closed"
                t_fill_note = f"entry order {su} - no position"
                log(f"opt entry terminal at placement: {su}")
                save_state(st)
            else:
                t_status = "pending_entry"      # resting: manage polls/cancels
                save_state(st)
            _place_tpo(t, st)
            st.setdefault("open", {})[tid] = {
                "id": tid, "msg_id": msg_id, "instrument": under,
                "direction": dirn, "entry": rec.credit, "qty": qty,
                "expiry": expiry, "status": t_status, "executor": "tradier",
                "venue": getattr(_TRADIER(), "venue", "tradier"),
                "order_id": t_order_id, "k": 1.0,
                "legs": _ml_legs,
                "replica_of": norm.get("replica_of"),
                "structure": "fly" if len(legs) >= 4 else "vertical",
                "opened": now(), "fill_note": t_fill_note, "pnl": None,'''

src = pathlib.Path("james_pipe.py").read_text(encoding="utf-8")

# Apply single-leg fix
if src.count(old_single) == 1:
    src = src.replace(old_single, new_single, 1)
    print("SINGLE-LEG FIX APPLIED")
else:
    print(f"Single-leg count: {src.count(old_single)}")
    exit(1)

# Multileg fix
if src.count(multileg_old) == 1:
    src = src.replace(multileg_old, multileg_new, 1)
    print("MULTILEG FIX APPLIED")
else:
    print(f"Multileg count: {src.count(multileg_old)}")
    # Find the exact text
    idx = src.find('st.setdefault("open", {})[tid] = {')
    if idx > 0:
        print(f"Found at {idx}")
        print(src[idx:idx+500])
    exit(1)

pathlib.Path("james_pipe.py").write_text(src, encoding="utf-8")
print("BOTH FIXES APPLIED SUCCESSFULLY")
