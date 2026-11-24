"""test_d150_preopen.py — the pre-open gate must verify catch-up AND LSE.

D150: message catch-up and LSE callability were live-continuous/weekly but
absent from the pre-open audit — a deaf window or a dead key could hide in
logs while the gate said GO. Guards: both checks exist, are wired into
main()'s component loop, and the catch-up check reads the UTC gap-check
line (timegm, not mktime).

Run: python test_d150_preopen.py   (exit 0 = green)
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import system_audit as sa          # noqa: E402

FAILS = []


def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)


src = (pathlib.Path(__file__).parent / "system_audit.py").read_text(
    encoding="utf-8")

check("D150: check_catchup exists and is callable",
      callable(getattr(sa, "check_catchup", None)))
check("D150: check_lse exists and is callable",
      callable(getattr(sa, "check_lse", None)))
i_main = src.index("def main()")
loop = src[i_main:i_main + 700]
check("D150: both checks wired into main's component loop",
      "check_catchup" in loop and "check_lse" in loop, loop[:200])
check("D150: catch-up parses the gap-check line as UTC (timegm, not mktime)",
      "timegm" in src[src.index("def check_catchup"):src.index("def check_lse")])
check("D150: LSE check does a live usage() call (key + quota end to end)",
      ".usage()" in src[src.index("def check_lse"):src.index("def _task_ready")])

# run both checks for real — they are read-only / 1 free call
import json
audit = {"max_qty": 1}
r1 = sa.check_catchup(audit)
check("D150: catch-up check passes on the live log", r1 is True)
r2 = sa.check_lse(audit)
check("D150: LSE check passes against the live key", r2 is True)


# ---- D151-era pattern guard: the money shape must never flip -------------
check("PATTERN: check_pattern exists and is callable",
      callable(getattr(sa, "check_pattern", None)))
check("PATTERN: wired into main's component loop",
      "check_pattern" in src[src.index("def main()"):])
r3 = sa.check_pattern({"max_qty": 1})
check("PATTERN: live book currently HELD (avg win >= avg loss)", r3 is True)


# ---- flipped pattern must WARN, never DOWN (trading never stops) ---------
import json as _json
_FH = sa.HERE
_D = pathlib.Path(__file__).parent / "_pattern_fixture"
_D.mkdir(exist_ok=True)
st_flip = {"closed": {}}
for i in range(20):
    st_flip["closed"][f"P{i}"] = {"pnl": (10.0 if i % 2 == 0 else -80.0),
                                  "exit_ts": "2026-11-23 12:00:00"}
(_D / "state.json").write_text(_json.dumps(st_flip), encoding="utf-8")
sa.HERE = _D
sa.STATUS.clear()
r4 = sa.check_pattern({"max_qty": 1})
downs = [s for s in sa.STATUS if s[2] == "DOWN"]
warns = [s for s in sa.STATUS if s[2] == "WARN"]
check("PATTERN: flipped book still returns True (never blocks)",
      r4 is True and not downs, str(downs))
check("PATTERN: flip raises a WARN, not a DOWN",
      any("FLIPPED" in str(s[1]) for s in warns), str(warns))
sa.HERE = _FH
import shutil; shutil.rmtree(_D, ignore_errors=True)

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)


