"""test_d289_claim_capture.py — the claim scores from the exit-precedence
route too (2026-12-11, msg 5112 "SPX may close around 7075/7080 today").

The word 'close' in its MARKET sense routed the claim through
exit_command_wins -> the branch rowed a PREDICTION event but never called
record_prediction, so the claim silently lost its scoring row. The claim
must SCORE wherever it is classified prediction.

Run: python test_d289_claim_capture.py   (exit 0 = green)
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp                     # noqa: E402

FAILS = []


def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)


jp.save_state = lambda st: None
jp.push = lambda t, s: None
jp.log = lambda m: None
jp.ledger_row = lambda r: None

# the 5112 shape routes through the exit-precedence branch
TXT = "SPX may close around 7075/7080 today"
check("the 5112 shape wins the exit-precedence route",
      jp.exit_command_wins(TXT), "exit_command_wins False")
check("and classifies as prediction",
      jp.non_entry_class(TXT) == "prediction", jp.non_entry_class(TXT))

# the branch must call record_prediction for the prediction class
REAL_REC = jp.record_prediction
calls = []
jp.record_prediction = lambda norm, msg_id, text: calls.append((msg_id, text))
try:
    import re
    src = pathlib.Path(jp.__file__).read_text(encoding="utf-8")
    m = re.search(r"if exit_command_wins\(text\):(.*?)\n    # ENTRY GATE",
                  src, re.S)
    body = m.group(1)
    check("the exit-precedence branch records predictions (D289)",
          "record_prediction" in body and
          'if cls == "prediction"' in body, body[:120])
finally:
    jp.record_prediction = REAL_REC

# the real record_prediction writes a scoring row
import csv, tempfile, os
tmp = pathlib.Path(tempfile.mkdtemp()) / "pred.csv"
jp.PRED_FILE = tmp
jp.record_prediction({"instrument": "SPX"}, "5112", TXT)
rows = list(csv.DictReader(tmp.open(encoding="utf-8")))
check("the claim lands in the scoring ledger",
      rows and rows[0].get("prediction", "").startswith("SPX may close"),
      str(rows)[:120])
check("and carries the level for the settle",
      "7075" in (rows[0].get("level") or "") or
      "7075" in (rows[0].get("prediction") or ""),
      str(rows[0].get("level")))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
