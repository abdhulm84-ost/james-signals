#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Fix the opt_id indentation bug"""

import pathlib

P = pathlib.Path(__file__).parent / "james_pipe.py"
src = P.read_text(encoding="utf-8")

# Fix the indentation - the fix was applied with wrong indentation
# Find the badly indented lines and fix them
old_bad = '''                        opt_id = f"{under} {expiry}"  # D329: multileg identifier
                        log(f"opt TRADIER {qty}x {opt_id} order {ex.order_id}")'''

new_fix = '''            opt_id = f"{under} {expiry}"  # D329: multileg identifier
            log(f"opt TRADIER {qty}x {opt_id} order {ex.order_id}")'''

n = src.count(old_bad)
if n > 0:
    src = src.replace(old_bad, new_fix, 1)
    src = src.replace(old_bad, new_fix, 1)
    pathlib.Path("james_pipe.py").write_text(src, encoding="utf-8")
    print(f"FIXED INDENTATION ({n} occurrences)")
else:
    print(f"Pattern not found, count: {src.count(old_bad)}")
