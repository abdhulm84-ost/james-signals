#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Fix the opt_id undefined bug in multileg fix"""

import pathlib

P = pathlib.Path(__file__).parent / "james_pipe.py"
src = P.read_text(encoding="utf-8")

# Find the line with the bug and fix it
old_bug = '''            log(f"opt TRADIER {qty}x {opt_id} order {ex.order_id}")'''

new_fix = '''            opt_id = f"{under} {expiry}"  # D329: multileg identifier
            log(f"opt TRADIER {qty}x {opt_id} order {ex.order_id}")'''

if src.count(old_bug) == 1:
    src = src.replace(old_bug, new_fix, 1)
    pathlib.Path("james_pipe.py").write_text(src, encoding="utf-8")
    print("OPT_ID BUG FIXED")
else:
    print(f"Count: {src.count(old_bug)}")
