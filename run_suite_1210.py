"""run_suite_1210.py — the full-suite ship-gate runner (D270/D271).
Runs every test_*.py, prints GREEN/RED per file unbuffered, exits nonzero
on any red. One-shot tool for the 2026-12-10 ship; safe to delete after.
"""
import pathlib
import subprocess
import sys
import time

tests = sorted(pathlib.Path(__file__).parent.glob('test_*.py'))
green, red = [], []
t0 = time.time()
for t in tests:
    try:
        r = subprocess.run([sys.executable, t.name], capture_output=True,
                           text=True, timeout=300, cwd=str(pathlib.Path(__file__).parent))
    except subprocess.TimeoutExpired:
        red.append(t.name)
        print(f"RED    {t.name}  (TIMEOUT)", flush=True)
        continue
    if r.returncode == 0:
        green.append(t.name)
        print(f"GREEN  {t.name}", flush=True)
    else:
        red.append(t.name)
        print(f"RED    {t.name}", flush=True)
        for l in (r.stdout or "").splitlines():
            if l.startswith("FAIL"):
                print(f"       {l}", flush=True)
print(f"=== {len(green)} green / {len(red)} red  ({time.time() - t0:.0f}s)", flush=True)
print("RED:", red, flush=True)
raise SystemExit(0 if not red else 1)