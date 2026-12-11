#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Fix both opt_id undefined bugs"""

import pathlib

P = pathlib.Path(__file__).parent / "james_pipe.py"
src = P.read_text(encoding="utf-8")

# Fix both occurrences - add opt_id definition before each log statement
old_bug = 'log(f"opt TRADIER {qty}x {opt_id} order {ex.order_id}")'
new_fix = '''            opt_id = f"{under} {expiry}"  # D329: multileg identifier
            log(f"opt TRADIER {qty}x {opt_id} order {ex.order_id}")'''

n = src.count(old_bug)
if n == 2:
    src = src.replace(old_bug, new_fix, 1)  # Fix first occurrence
    src = src.replace(old_bug, new_fix, 1)  # Fix second occurrence
    pathlib.Path("james_pipe.py").write_text(src, encoding="utf-8")
    print("BOTH OPT_ID BUGS FIXED")
else:
    print(f"Count: {src.count(old_bug)}")
