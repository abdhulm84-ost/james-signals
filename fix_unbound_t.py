#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Fix the UnboundLocalError: 't' not defined in multileg section"""

import pathlib

P = pathlib.Path(__file__).parent / "james_pipe.py"
src = P.read_text(encoding="utf-8")

# Fix the multileg section - need to create local t dict before using it
old_bug = '''            # D329 (2026-12-12): FIX GHOST POSITIONS - set status to pending_entry on placement,
            # then verify fill before marking open_tradier (same as open_option_trade pattern)
            t_status = "pending_entry"
            t_fill_note = ex.reason
            t_order_id = ex.order_id
            opt_id = f"{under} {expiry}"  # D329: multileg identifier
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
            st.setdefault("open", {})[tid] = {'''

new_fix = '''            # D329 (2026-12-12): FIX GHOST POSITIONS - set status to pending_entry on placement,
            # then verify fill before marking open_tradier (same as open_option_trade pattern)
            t_status = "pending_entry"
            t_fill_note = ex.reason
            t_order_id = ex.order_id
            opt_id = f"{under} {expiry}"  # D329: multileg identifier
            log(f"opt TRADIER {qty}x {opt_id} order {ex.order_id}")
            # FILL VERIFICATION: acceptance is not a fill - verify before marking open
            time.sleep(3)
            st_o, fill = _tradier_close_status(ex.order_id)
            su = (st_o or "").upper()
            # Create local trade dict for fill verification (same pattern as single-leg)
            t = {
                "id": tid, "msg_id": msg_id, "instrument": under,
                "direction": dirn, "entry": rec.credit, "qty": qty,
                "expiry": expiry, "status": "pending_entry", "executor": "tradier",
                "venue": getattr(_TRADIER(), "venue", "tradier"),
                "order_id": ex.order_id, "k": 1.0,
                "legs": _ml_legs,
                "replica_of": norm.get("replica_of"),
                "structure": "fly" if len(legs) >= 4 else "vertical",
                "opened": now(), "fill_note": ex.reason, "pnl": None,
            }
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
            st.setdefault("open", {})[tid] = {'''

n = src.count(old_bug)
if n > 0:
    src = src.replace(old_bug, new_fix, 1)
    print(f"FIXED ({n} occurrences)")
else:
    print(f"Pattern not found, count: {src.count(old_bug)}")

pathlib.Path("james_pipe.py").write_text(src, encoding="utf-8")
print("FIX APPLIED")
