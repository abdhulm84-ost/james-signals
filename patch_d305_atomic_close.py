#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Patch to implement Atomic mleg CLOSE for TPO, stop, and target (D305)."""

import pathlib

P = pathlib.Path(__file__).parent / "james_pipe.py"
src = P.read_text(encoding="utf-8")
orig = src


def sub(anchor, repl, label):
    global src
    n = src.count(anchor)
    if n != 1:
        print(f"WARNING: {label} anchor count = {n}")
    else:
        src = src.replace(anchor, repl, 1)
        print(f"OK  {label}")


# ============================================================
# 1. ADD HELPER: _venue_close_mleg (atomic mleg close)
# ============================================================

HELPER = '''def _venue_close_mleg(t, limit_price=None, qty=None, tif="gtc"):
    """D305 (2026-12-13): ATOMIC multi-leg CLOSE via venue's mleg order.
    Uses the venue's native mleg order_class for all-or-nothing close.
    Falls back to per-leg if mleg not supported.
    Returns ExecResult with order_id (single for mleg, comma-joined for per-leg)."""
    try:
        ex = _venue_exec(t)
        if hasattr(ex, "_submit_mleg_close"):
            # Venue supports atomic mleg close (Alpaca)
            legs = t.get("legs") or []
            if legs:
                return ex._submit_mleg_close(t, t.get("legs") or [], qty, limit_price, tif)
    except Exception as e:
        log(f"D305 mleg close failed, falling back to per-leg: {e}")
    # Fallback to per-leg close
    return _venue_exec(t).close(t, limit_price=limit_price, qty=qty, tif=tif)


'''

# Add helper before _place_tpo
HELPER_ANCHOR = '''def _place_tpo(t, st):'''
sub("def _place_tpo(t, st):", HELPER + "\ndef _place_tpo(t, st):", "Add _venue_close_mleg helper")

# ============================================================
# 2. FIX _place_tpo: Use atomic mleg close for TPO
# ============================================================

OLD_TPO_CLOSE = '''    try:
        try:
            ex = _TRADIER().close({**t, "legs": legs or t.get("legs")},
                                  limit_price=px, tif="gtc")
        except TypeError:
            # the older venue doubles (and the pre-D284 interface) take no
            # tif kwarg — the plain close still places (the day form)
            ex = _TRADIER().close({**t, "legs": legs or t.get("legs")},
                                  limit_price=px)'''

NEW_TPO_CLOSE = '''    # D305 (2026-12-13): ATOMIC mleg CLOSE for TPO
    # Use venue's atomic mleg order for all-or-nothing close
    # Falls back to per-leg if mleg not supported
    try:
        ex = _venue_close_mleg(t, limit_price=px, qty=t.get("qty"), tif="gtc")'''

sub(OLD_TPO_CLOSE, NEW_TPO_CLOSE, "Replace TPO close with atomic mleg")

# ============================================================
# 3. FIX execute_exit_action: Use atomic mleg close for multileg
# ============================================================

OLD_EXEC_EXIT = '''    for t in matched:
        if t.get("executor") == "opt":'''

NEW_EXEC_EXIT = '''    for t in matched:
        # D305: Use atomic mleg close for multileg positions
        if t.get("executor") == "opt" and t.get("legs"):'''

sub(OLD_EXEC_EXIT, NEW_EXEC_EXIT, "Add multileg check to execute_exit_action")

# Find the close call inside execute_exit_action
OLD_CLOSE_CALL = '''            close_trade(t, fill_px, ea.close_reason or "exit", st)'''

NEW_CLOSE_CALL = '''            # D305: Use atomic mleg close for multileg
            if t.get("legs"):
                close_trade(t, fill_px, ea.close_reason or "exit", st, use_mleg_close=True)
            else:
                close_trade(t, fill_px, ea.close_reason or "exit", st)'''

sub(OLD_CLOSE_CALL, NEW_CLOSE_CALL, "Use atomic mleg close in execute_exit_action")

# ============================================================
# 4. MODIFY close_trade to accept use_mleg_close parameter
# ============================================================

OLD_CLOSE_TRADE_SIG = '''def close_trade(t, exit_price, reason, st):'''

NEW_CLOSE_TRADE_SIG = '''def close_trade(t, exit_price, reason, st, use_mleg_close=False):'''

sub(OLD_CLOSE_TRADE_SIG, NEW_CLOSE_TRADE_SIG, "Add use_mleg_close parameter to close_trade")

# Find where close_trade calls _venue_exec().close() for multileg
OLD_MLEG_CLOSE = '''        ex = _venue_exec(t).close(t, limit_price=_lim, qty=_cq)'''

NEW_MLEG_CLOSE = '''        # D305: Use atomic mleg close for multileg positions
        if use_mleg_close and t.get("legs"):
            ex = _venue_close_mleg(t, limit_price=_lim, qty=_cq)
        else:
            ex = _venue_exec(t).close(t, limit_price=_lim, qty=_cq)'''

sub(OLD_MLEG_CLOSE, NEW_MLEG_CLOSE, "Use atomic mleg close when requested")

# ============================================================
# 5. Fix stop/target close in manage_once to use atomic mleg
# ============================================================

# Find where stop/target triggers close_trade
OLD_STOP_CLOSE = '''                    close_trade(t, t["stop"],
                            f"stop hit ({mk:.2f} >= {t[\"stop\"]:.2f})", st)'''

NEW_STOP_CLOSE = '''                    # D305: Use atomic mleg close for multileg stops
                    close_trade(t, t["stop"],
                                f"stop hit ({mk:.2f} >= {t[\"stop\"]:.2f})", st,
                                use_mleg_close=bool(t.get("legs")))'''

sub(OLD_STOP_CLOSE, NEW_STOP_CLOSE, "Atomic mleg close for stops")

OLD_TARGET_CLOSE = '''                    close_trade(t, _tg,
                                f"target hit ({mk:.2f} <= {_tg:.2f})", st)'''

NEW_TARGET_CLOSE = '''                    # D305: Use atomic mleg close for multileg targets
                    close_trade(t, _tg,
                                f"target hit ({mk:.2f} <= {_tg:.2f})", st,
                                use_mleg_close=bool(t.get("legs")))'''

sub(OLD_TARGET_CLOSE, NEW_TARGET_CLOSE, "Atomic mleg close for targets")

# ============================================================
# 6. Fix partial close (trim) to use atomic mleg for multileg
# ============================================================

OLD_TRIM_CLOSE = '''                close_trade(t, fill_px, "trim", st)'''

NEW_TRIM_CLOSE = '''                # D305: Atomic mleg close for multileg trims
                close_trade(t, fill_px, "trim", st, use_mleg_close=bool(t.get("legs")))'''

sub(OLD_TRIM_CLOSE, NEW_TRIM_CLOSE, "Atomic mleg close for trims")

# Apply all patches
ast.parse(src)
P.write_text(src, encoding="utf-8")
print(f"\nWROTE {P}  ({len(src) - len(orig):+d} chars)")
print("D305 ATOMIC MLEG CLOSE PATCHES APPLIED")
