"""Probe: run a test file with market_open_now forced True (simulates in-session)."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp
jp.market_open_now = lambda: True
target = sys.argv[1]
src = pathlib.Path(target).read_text(encoding="utf-8")
ns = {"__file__": str(pathlib.Path(target).resolve()), "__name__": "__main__"}
try:
    exec(compile(src, target, "exec"), ns)
except SystemExit as e:
    print("EXIT", e.code)
