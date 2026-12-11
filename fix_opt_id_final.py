#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Fix the opt_id undefined bug in multileg section"""

import pathlib

P = pathlib.Path(__file__).parent / "james_pipe.py"
src = P.read_text(encoding="utf-8")

# Fix the multileg section - add opt_id definition before the log statement
old_bug = '''            t_status = "pending_entry"
            t_fill_note = ex.reason
            t_order_id = ex.order_id
            log(f"opt TRADIER {qty}x {opt_id} order {ex.order_id}")'''

new_fix = '''            t_status = "pending_entry"
            t_fill_note = ex.reason
            t_order_id = ex.order_id
            opt_id = f"{under} {expiry}"  # D329: multileg identifier
            log(f"opt TRADIER {qty}x {opt_id} order {ex.order_id}")'''

n = src.count(old_bug)
if n > 0:
    src = src.replace(old_bug, new_fix, 1)
    print(f"FIXED ({n} occurrences)")
else:
    print(f"Pattern not found, count: {src.count(old_bug)}")

pathlib.Path("james_pipe.py").write_text(src, encoding="utf-8")
print("FIX APPLIED")
