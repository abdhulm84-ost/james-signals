# -*- coding: utf-8 -*-
"""patch_d291c.py — the small-module battery (2026-12-11 full-stack scan).

- entry_confidence.py: the min-hold clocks parsed UTC 'opened' strings with
  time.mktime (NZ local) — age inflated +13h, so the D286/D154 min-holds were
  no-ops and mark-noise exits fired the minute after entry (the AVGO class).
  calendar.timegm is the UTC parse (the trap the main pipe already documents).
- james_exec.py: place_stock's NameError ('trade' undefined) killed the whole
  Tradier equity lane and looped every equity close at the backoff ceiling.
"""
import ast
import pathlib

HERE = pathlib.Path(__file__).parent


def sub(path, anchor, repl, label, all=False):
    src = path.read_text(encoding="utf-8")
    n = src.count(anchor)
    if not all:
        assert n == 1, f"{label}: anchor count {n} != 1"
    else:
        assert n >= 1, f"{label}: anchor not found"
    src = src.replace(anchor, repl) if all else src.replace(anchor, repl, 1)
    ast.parse(src)
    path.write_text(src, encoding="utf-8")
    print(f"OK  {label} ({n} site(s)) -> {path.name}")


EC = HERE / "entry_confidence.py"
sub(EC, "import time", "import calendar\nimport time",
    "entry_confidence: calendar import")
sub(EC, "time.mktime(time.strptime(", "calendar.timegm(time.strptime(",
    "entry_confidence: UTC min-hold clocks", all=True)

JE = HERE / "james_exec.py"
sub(JE, '"duration": getattr(trade, "duration", "day")},',
    '"duration": "day"},',
    "james_exec: place_stock NameError")
print("WROTE entry_confidence.py + james_exec.py")
