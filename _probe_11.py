"""Probe: current behavior of the 11 test_capture failures."""
import james_pipe as jp

print("== exit_command_wins probes")
for t in ["pl book gains",
          "Take gains on all SPX Bear calls if any free runners, SPX Back to 7710",
          "Took gains in all trades of funded accounts",
          "Be ready to book gains on SPX Bull Puts of today and tomorrow when you see them in Green"]:
    print(f"  {t[:60]!r:65} -> {jp.exit_command_wins(t)}")

print("== _conditional_advice probes")
for t in ["pl book gains",
          "Take gains on all SPX Bear calls if any free runners, SPX Back to 7710",
          "Be ready to book gains on SPX Bull Puts of today and tomorrow when you see them in Green"]:
    print(f"  {t[:60]!r:65} -> {jp._conditional_advice(t)}")

print("== _exit_whole probes")
for t in ["pl book gains", "book gains",
          "Take gains on all SPX Bear calls if any free runners, SPX Back to 7710"]:
    print(f"  {t[:60]!r:65} -> {jp._exit_whole(t)}")

print("== has_tradeable_content probes (hands-off fn)")
for t in ["pl book gains", "book gains"]:
    print(f"  {t!r:65} -> {jp.has_tradeable_content(t)}")

# no-scope scenario
_cC = []
jp.close_trade = lambda t, px, why, st: _cC.append(t["id"])
jp.close_option = lambda t, px, q, why, st: _cC.append("OPT:" + t["id"])
stC = {"seen_msg": {}, "open": {}, "closed": {}, "alerts_today": 0}
stC["open"]["F1"] = {"id": "F1", "instrument": "FISV 52C", "symbol": "FISV",
                     "executor": "tradier", "status": "open_tradier",
                     "opt_id": "FISV 261106C00052000", "direction": "long",
                     "expiry": "2026-12-07", "qty": 1, "entry": 1.0}
stC["open"]["BLK1"] = {"id": "BLK1", "instrument": "BLK", "symbol": "BLK",
                       "executor": "tradier", "status": "open_tradier",
                       "direction": "short", "qty": 1, "entry": 4.8}
jp.handle_exit_update("exit", {"instrument": None, "direction": "short"},
                      "x", stC, "pl book gains")
print("== no-scope: closed ->", _cC, "(test expects [])")
