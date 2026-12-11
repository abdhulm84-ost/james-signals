#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Fix the duplicated/indented opt_id lines - v2"""

import pathlib

P = pathlib.Path(__file__).parent / "james_pipe.py"
src = P.read_text(encoding="utf-8")

# Fix the first occurrence (around line 121397)
old_bad1 = '''            t["status"] = "pending_entry"
            t["fill_note"] = ex.reason
                        opt_id = f"{under} {expiry}"  # D329: multileg identifier
                        opt_id = f"{under} {expiry}"  # D329: multileg identifier
            log(f"opt TRADIER {qty}x {opt_id} order {ex.order_id}")'''

new_fix1 = '''            t["status"] = "pending_entry"
            t["fill_note"] = ex.reason
            opt_id = f"{under} {expiry}"  # D329: multileg identifier
            log(f"opt TRADIER {qty}x {opt_id} order {ex.order_id}")'''

# Fix the second occurrence (around line 121479)
old_bad2 = '''            t_status = "pending_entry"
            t_fill_note = ex.reason
            t_order_id = ex.order_id
                  opt_id = f"{under} {expiry}"  # D329: multileg identifier
                        opt_id = f"{under} {expiry}"  # D329: multileg identifier
            log(f"opt TRADIER {qty}x {opt_id} order {ex.order_id}")'''

new_fix2 = '''            t_status = "pending_entry"
            t_fill_note = ex.reason
            t_order_id = ex.order_id
            opt_id = f"{under} {expiry}"  # D329: multileg identifier
            log(f"opt TRADIER {qty}x {opt_id} order {ex.order_id}")'''

src = pathlib.Path("james_pipe.py").read_text(encoding="utf-8")

# Fix first occurrence
n1 = src.count(old_bad1)
if n1 > 0:
    src = src.replace(old_bad1, new_fix1, 1)
    print("FIXED FIRST OCCURRENCE")

# Fix second occurrence
n2 = src.count(old_bad2)
if n2 > 0:
    src = src.replace(old_bad2, new_fix2, 1)
    print("FIXED SECOND OCCURRENCE")

pathlib.Path("james_pipe.py").write_text(src, encoding="utf-8")
print("FIXES APPLIED")
