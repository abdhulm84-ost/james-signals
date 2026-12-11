# -*- coding: utf-8 -*-
"""patch_sizing_tests.py — re-pin the sizing tests to the user's 1-lot rule
(2026-12-11: "we made 3 instead 1 lot as you were confident doing so").

The rule: lots_per_trade=1, max_qty=1 until the venue-truth guard is silent
through the proof period; the user's word restores. The rule-design norm:
the rule's tests ship with it. Band-logic / knob-logic checks keep testing
the RULE by raising the ceiling in-test; the default checks pin 1.
"""
import pathlib

HERE = pathlib.Path(__file__).parent


def edit(fname, pairs):
    p = HERE / fname
    s = p.read_text(encoding="utf-8")
    for old, new in pairs:
        n = s.count(old)
        assert n == 1, f"{fname}: anchor count {n} != 1 :: {old[:60]!r}"
        s = s.replace(old, new, 1)
    p.write_text(s, encoding="utf-8")
    print(f"OK  {fname} ({len(pairs)} edits)")


# ---- test_d218_lots3.py: the DEFAULT + ceiling checks pin the new rule
edit("test_d218_lots3.py", [
    ('''# ---- 1. the standard size is 3 (the lots_per_trade default) --------------
check("D218: the standard size is 3 lots",
      jp.sized_qty(None) == 3 and jp.sized_qty(0) == 3, str(jp.sized_qty(None)))''',
     '''# ---- 1. the standard size is 1 (the 2026-12-11 proof-period rule) --------
check("D218: the standard size is 1 lot (the user's 2026-12-11 rule)",
      jp.sized_qty(None) == 1 and jp.sized_qty(0) == 1, str(jp.sized_qty(None)))'''),
    ('''check("D218: a stated size wins (2 stays 2)",
      jp.sized_qty(2) == 2, str(jp.sized_qty(2)))
check("D218: the ceiling clamps a stated 5 to 3",
      jp.sized_qty(5) == 3, str(jp.sized_qty(5)))''',
     '''check("D218: a stated size clamps to the proof-period ceiling (2 -> 1)",
      jp.sized_qty(2) == 1, str(jp.sized_qty(2)))
check("D218: the ceiling clamps a stated 5 to 1",
      jp.sized_qty(5) == 1, str(jp.sized_qty(5)))'''),
    ('''jp.CFG["lots_per_trade"] = 2
check("D218: lots_per_trade is honoured (config 2 -> 2)",
      jp.sized_qty(None) == 2, str(jp.sized_qty(None)))
jp.CFG["lots_per_trade"] = 3
check("D218: restored to 3", jp.sized_qty(None) == 3, str(jp.sized_qty(None)))''',
     '''jp.CFG["lots_per_trade"] = 2
jp.CFG["max_qty"] = 3
check("D218: lots_per_trade is honoured (config 2 -> 2, ceiling raised)",
      jp.sized_qty(None) == 2, str(jp.sized_qty(None)))
jp.CFG["lots_per_trade"] = 1
jp.CFG["max_qty"] = 1
check("D218: restored to the 1-lot proof-period default",
      jp.sized_qty(None) == 1, str(jp.sized_qty(None)))'''),
])

# ---- test_d226_band_lots.py: the band RULE keeps its 3-lot regime in-test
edit("test_d226_band_lots.py", [
    ('''check("D226: the red band (1W/8L) holds 1 lot",''',
     '''# the rule-logic regime: raise the ceiling so the band rules stay testable
# (the proof-period default of 1 lot is pinned at the end of this file)
jp.CFG["lots_per_trade"] = 3
jp.CFG["max_qty"] = 3
check("D226: the red band (1W/8L) holds 1 lot",'''),
    ('''check("D226: the band_stats lookup returns the triple",
      isinstance(jpat.band_stats("SPX|vertical_credit|bullish|1-2|thin|hold"), tuple))''',
     '''check("D226: the band_stats lookup returns the triple",
      isinstance(jpat.band_stats("SPX|vertical_credit|bullish|1-2|thin|hold"), tuple))
jp.CFG["lots_per_trade"] = 1
jp.CFG["max_qty"] = 1
check("D226: the proof-period default is 1 lot (user 2026-12-11)",
      jp.sized_qty(None) == 1 and jp.sized_qty(5) == 1,
      f"{jp.sized_qty(None)}/{jp.sized_qty(5)}")'''),
])

# ---- test_d230_sizing_wiring.py: same shape
edit("test_d230_sizing_wiring.py", [
    ('''check("D230: the red band now clamps the size to 1",''',
     '''# the rule-logic regime (see test_d226): ceiling raised, restored at the end
jp.CFG["lots_per_trade"] = 3
jp.CFG["max_qty"] = 3
check("D230: the red band now clamps the size to 1",'''),
    ('''check("D230: the stamped norm qty is the sized 3 (the order input)",
      norm["qty"] == 3 == qty, str(norm))''',
     '''check("D230: the stamped norm qty is the sized 3 (the order input)",
      norm["qty"] == 3 == qty, str(norm))
jp.CFG["lots_per_trade"] = 1
jp.CFG["max_qty"] = 1
check("D230: the proof-period default is 1 lot (user 2026-12-11)",
      jp.sized_qty(None) == 1, str(jp.sized_qty(None)))'''),
])

# ---- the remaining five: the ceiling assertions move 3 -> 1
edit("test_d131_orphan.py", [
    ('''check("unsent pending row is capped to the 3-lot ceiling (D218)",
      st["open"]["A-SENTLESS"]["qty"] == 3, str(st["open"]["A-SENTLESS"]["qty"]))''',
     '''check("unsent pending row is capped to the 1-lot proof-period ceiling",
      st["open"]["A-SENTLESS"]["qty"] == 1, str(st["open"]["A-SENTLESS"]["qty"]))'''),
    ('''      t4["qty"] == 3, str(t4["qty"]))''',
     '''      t4["qty"] == 1, str(t4["qty"]))'''),
])
edit("test_d179_expiry_text.py", [
    ('''check("D219: the add lands on the open position (+3 lots, D218)",
      _pos.get("qty") == 4, str(_pos.get("qty")))''',
     '''check("D219: the add lands on the open position (+1, the proof-period cap)",
      _pos.get("qty") == 2, str(_pos.get("qty")))'''),
])
edit("test_capture.py", [
    ('''check("sizing: 60% quality keeps the stated size, capped at the 3-lot ceiling (D218)",
      PLACED and PLACED[0].qty == 3, str(PLACED[0].qty if PLACED else None))''',
     '''check("sizing: 60% quality keeps the stated size, capped at the 1-lot ceiling",
      PLACED and PLACED[0].qty == 1, str(PLACED[0].qty if PLACED else None))'''),
    ('''check("multi-TO-OPEN ticket: places the SPREAD (short), qty capped at the 3-lot ceiling (D218)",
      PLACED and PLACED[0].direction == "short" and PLACED[0].qty == 3,''',
     '''check("multi-TO-OPEN ticket: places the SPREAD (short), qty capped at the 1-lot ceiling",
      PLACED and PLACED[0].direction == "short" and PLACED[0].qty == 1,'''),
    ('''check("3955: ticket noise -> SPXW, qty capped at the 3-lot ceiling (D218)",
      PLACED and PLACED[0].underlying == "SPXW" and PLACED[0].qty == 3,''',
     '''check("3955: ticket noise -> SPXW, qty capped at the 1-lot ceiling",
      PLACED and PLACED[0].underlying == "SPXW" and PLACED[0].qty == 1,'''),
])
edit("test_aged_retry_expiry.py", [
    ('''check("qty: a stated size clamps to the 3-lot ceiling (D218)",
      jp.resolve_qty(4) == 3, str(jp.resolve_qty(4)))
check("qty: even a stated 10 clamps to the 3-lot ceiling (D218)",
      jp.resolve_qty(10) == 3, str(jp.resolve_qty(10)))''',
     '''check("qty: a stated size clamps to the 1-lot proof-period ceiling",
      jp.resolve_qty(4) == 1, str(jp.resolve_qty(4)))
check("qty: even a stated 10 clamps to the 1-lot proof-period ceiling",
      jp.resolve_qty(10) == 1, str(jp.resolve_qty(10)))'''),
])
edit("test_morning_fixes.py", [
    ('''check("0.56 keeps full size, capped at the 3-lot ceiling (D218)", q56 == 3, str(q56))''',
     '''check("0.56 keeps full size, capped at the 1-lot ceiling", q56 == 1, str(q56))'''),
])

print("WROTE sizing test re-pin")
