#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Patch to fix ghost positions: move open_tradier status to AFTER fill verification
in open_option_trade (same pattern should apply to open_multileg_tradier)."""

import pathlib

P = pathlib.Path(__file__).parent / "james_pipe.py"
src = P.read_text(encoding="utf-8")
orig = src

# The bug: at line ~2708, it sets status to "open_tradier" on placement success,
# THEN does fill verification. If fill fails or order expires, status is wrong.
# Fix: set status to "pending_entry" on placement, then verify fill,
# only set "open_tradier" if fill confirmed.

old_block = '''        ex = _TRADIER().place(_rec)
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

new_block = '''        ex = _TRADIER().place(_rec)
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

if src.count(old_block) == 1:
    src = src.replace(old_block, new_block, 1)
    print("SINGLE-LEG FIX APPLIED")
else:
    print(f"OLD BLOCK COUNT: {src.count(old_block)}")
    exit(1)

P.write_text(src, encoding="utf-8")
print("SINGLE-LEG FIX APPLIED - now fixing multileg...")

# Now fix the multileg section
# Find the multileg placement section
multileg_old = '''        ex = _TRADIER().place(rec)
        if ex.ok:
            if add_target and add_target in st.get("open", {}):
                # EXPLICIT ADD: merge into the open position, weighted avg credit
                p = st["open"][add_target]
                old_q, old_e = p.get("qty") or 1, p.get("entry")
                new_q = old_q + qty
                if rec.credit is not None and old_e is not None:
                    p["entry"] = round((old_e * old_q + rec.credit * qty) / new_q, 4)
                p["qty"] = new_q
                p.setdefault("adds", []).append(
                    {"msg_id": msg_id, "qty": qty, "credit": rec.credit,
                     "order_id": ex.order_id, "expiry": expiry, "ts": now()})
                p["fill_note"] = (f"add msg {msg_id}: +{qty} @ {rec.credit} "
                                  f"(order {ex.order_id}) - total {new_q}")
                ledger_row({"event": "ORDER", "trade_id": add_target, "msg_id": msg_id,
                            "instrument": under, "order_id": ex.order_id,
                            "qty": qty, "entry": rec.credit,
                            "reason": f"ADD +{qty} to {add_target} - total {new_q}",
                            "raw": (text or "")[:80]})
                log(f"multileg ADD msg {msg_id}: +{qty} to {add_target} -> {new_q} total")
                save_state(st)
                return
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
            _place_tpo(t, st)
        else:
            t["status"], t["fill_note"] = "order_failed", ex.reason'''

multileg_new = '''        ex = _TRADIER().place(rec)
        if ex.ok:
            if add_target and add_target in st.get("open", {}):
                # EXPLICIT ADD: merge into the open position, weighted avg credit
                p = st["open"][add_target]
                old_q, old_e = p.get("qty") or 1, p.get("entry")
                new_q = old_q + qty
                if rec.credit is not None and old_e is not None:
                    p["entry"] = round((old_e * old_q + rec.credit * qty) / new_q, 4)
                p["qty"] = new_q
                p.setdefault("adds", []).append(
                    {"msg_id": msg_id, "qty": qty, "credit": rec.credit,
                     "order_id": ex.order_id, "expiry": expiry, "ts": now()})
                p["fill_note"] = (f"add msg {msg_id}: +{qty} @ {rec.credit} "
                                  f"(order {ex.order_id}) - total {new_q}")
                ledger_row({"event": "ORDER", "trade_id": add_target, "msg_id": msg_id,
                            "instrument": under, "order_id": ex.order_id,
                            "qty": qty, "entry": rec.credit,
                            "reason": f"ADD +{qty} to {add_target} - total {new_q}",
                            "raw": (text or "")[:80]})
                log(f"multileg ADD msg {msg_id}: +{qty} to {add_target} -> {new_q} total")
                save_state(st)
                return
            # D329 (2026-12-12): FIX GHOST POSITIONS - set status to pending_entry on placement,
            # then verify fill before marking open_tradier (same as open_option_trade pattern)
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
                save_state(st)
            else:
                t["status"] = "pending_entry"      # resting: manage polls/cancels
                save_state(st)
            _place_tpo(t, st)
        else:
            t["status"], t["fill_note"] = "order_failed", ex.reason'''

# Apply both fixes
if src.count(old_block) == 1 and src.count(multileg_old) == 1:
    src = src.replace(old_block, new_block, 1)
    src = src.replace(multileg_old, multileg_new, 1)
    print("BOTH FIXES APPLIED")
else:
    print(f"Single-leg count: {src.count(old_block)}")
    print(f"Multileg count: {src.count(multileg_old)}")
    exit(1)

P.write_text(src, encoding="utf-8")
print("PATCH APPLIED SUCCESSFULLY")
