"""test_d260_level_cache.py — the levels note never starves again
(2026-12-08, the RUT miss postmortem: a 429 starved the ts-note at the
very decision moment it was built for — the shelf context that would
have named the carve-out class was blank on the row).

The last-good levels now survive restarts and rate limits (the disk
copy, atomic per D210); stale beats absent.

Run: python test_d260_level_cache.py   (exit 0 = green)
"""
import json, pathlib, sys, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import terrashade_feed as ts        # noqa: E402

FAILS = []
def check(name, got, want):
    ok = got == want
    print(f"{'PASS' if ok else 'FAIL'}  {name}  = {got!r}"
          + ("" if ok else f"  want {want!r}"))
    if not ok:
        FAILS.append(name)

tmpdir = pathlib.Path(tempfile.mkdtemp())
ts.TS_DISK = tmpdir / "ts_levels_cache.json"
GOOD = {"symbol": "RUT", "spot": 2739.45, "put_wall": 2750.0,
        "call_wall": 2800.0, "zero_gamma": 2786.88, "king": 2700.0}

print("D260 — the fresh fetch writes through to the disk")
ts._CACHE.clear()
ts._get = lambda *a, **k: dict(GOOD)
lv = ts.levels("RUT")
check("the fetch serves", lv.get("spot"), 2739.45)
check("the disk copy exists", ts.TS_DISK.exists(), True)
saved = json.loads(ts.TS_DISK.read_text(encoding="utf-8"))
check("the disk carries the symbol", "RUT" in saved, True)
check("the tmp file is gone (the atomic replace)",
      (tmpdir / "ts_levels_cache.json.tmp").exists(), False)

print("D260 — a 429 serves the stale disk copy (the miss lesson)")
ts._CACHE.clear()
ts._get = lambda *a, **k: None        # the rate-limit shape
lv = ts.levels("RUT")
check("the stale copy survives", (lv or {}).get("put_wall"), 2750.0)

print("D260 — a fresh process (no memory cache) still serves from disk")
ts._CACHE.clear()
lv = ts.levels("RUT")
check("the disk reload works", (lv or {}).get("king"), 2700.0)

print("D260 — an unknown symbol with no disk copy says nothing")
check("no data -> None", ts.levels("ZZZZ"), None)

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
