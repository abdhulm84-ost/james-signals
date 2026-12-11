#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Patch to fix ghost positions: move open_tradier status to AFTER fill verification
in open_multileg_tradier (same pattern as open_option_trade)."""

import pathlib
import re

P = pathlib.Path(__file__).parent / "james_pipe.py"
src = P.read_text(encoding="utf-8")
orig = src

# Find the multileg placement section - specifically the "else:" branch after add_target handling
# We need to find: t["order_id"], t["status"] = ex.order_id, "open_tradier" in the multileg section

# Search for the specific pattern in the multileg section
# The pattern is after the add_target handling, where it does:
# t["order_id"], t["status"] = ex.order_id, "open_tradier"
# _place_tpo(t, st)
# t["fill_note"] = ex.reason
# log(...)
# time.sleep(3)
# st_o, fill = _tradier_close_status(ex.order_id)
# etc.

# Let's find the exact location by searching for the pattern in the multileg section
# The multileg section starts after "def open_multileg_tradier"
idx_func = src.find("def open_multileg_tradier")
if idx_func < 0:
    print("Function not found")
    exit(1)

section = src[idx_func:]

# Find the placement section: ex = _TRADIER().place(rec)
m = re.search(r'ex = _TRADIER\(\)\.place\(rec\)', section)
if not m:
    print("Placement not found")
    exit(1)

place_idx = idx_func + m.start()
print(f"Placement at absolute index: {place_idx}")

# Find the "if ex.ok:" after placement
sub = src[place_idx:]
m2 = re.search(r'if ex\.ok:', sub)
if not m2:
    print("ex.ok not found")
    exit(1)

ok_idx = place_idx + m2.start()
print(f"ex.ok at: {ok_idx}")

# Find the "else:" for ex.ok (the failure branch)
# We need to find the full block
sub2 = src[ok_idx:]
# Find the end of the if ex.ok block - look for the matching else or end of function
# Let's look for the pattern: t["order_id"], t["status"] = ex.order_id, "open_tradier"
m3 = re.search(r't\["order_id"\], t\["status"\] = ex\.order_id, "open_tradier"', src[place_idx:])
if not m3:
    print("Pattern not found")
    exit(1)

pattern_idx = place_idx + m3.start()
print(f"Pattern at: {pattern_idx}")

# Print context around it
print(src[pattern_idx-200:pattern_idx+1000])
