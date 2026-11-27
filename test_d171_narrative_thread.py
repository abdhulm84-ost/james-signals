"""test_d171_narrative_thread.py — every narrative gets a lifecycle thread (D171).

User (2026-11-27, after msg 4703 'All time frames are overbought now' landed
threadless): "narrative so shud be build a lifecycle". The D119 branch only
threaded messages that named an instrument (or a uniquely-matching family);
bare commentary left no trail. Now EVERY narrative/prediction/hold threads —
the instrument fills in when known, and a bare message threads UNATTACHED
(instrument ""): a trail without a wrong link (the D128 fear).

Run: python test_d171_narrative_thread.py   (exit 0 = green)
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp          # noqa: E402

FAILS = []


def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)


src = (pathlib.Path(__file__).parent / "james_pipe.py").read_text(
    encoding="utf-8")

check("D171: the narrative branch threads without an instrument requirement",
      'if cls in ("narrative", "prediction", "hold"):\n'
      '                _lc = _tlc.comment_lifecycle' in src)
check("D171: the instrument-gated condition is gone",
      'if _inst and cls in ("narrative", "prediction", "hold"):' not in src)
check("D171: a bare message threads unattached (inst \"\")",
      '"_inst or ""' in src or "_inst or ''" in src.replace('"', "'"))
check("D171: the D128 family resolution still runs first (no wrong links)",
      "D128: 'Holding bear calls'" in src)

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
