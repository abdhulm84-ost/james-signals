"""test_d244_result_card.py — the result-card amount capture (2026-12-04).

His uncalled indicator trades arrive as result cards after the fact
('Options > SPXW 7310/7325 Calls ITM +$1,275.00 12/4 · 15 Credit Spreads').
The vision ALREADY extracted pnl/qty/strikes/expiry (the log proves it for
m4921 +$2,250, m4924 +$825, m4925 +$1,275) but the flat shape had no
positions[] array — so portfolio_capture never ran and the dollars were
dropped. D244 synthesizes the single-card row so the book snapshot + the
outcome journal count his uncalled wins with real money.

Run: python test_d244_result_card.py   (exit 0 = green)
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_images as ji           # noqa: E402
import james_pipe as jp             # noqa: E402

FAILS = []
def check(name, got, want):
    ok = got == want
    print(f"{'PASS' if ok else 'FAIL'}  {name}  = {got!r}"
          + ("" if ok else f"  want {want!r}"))
    if not ok:
        FAILS.append(name)

print("D244 — the flat result card becomes a positions row")
CARD = {"underlying": "SPX", "instrument": "SPXW 7310 / 7325 Calls",
        "direction": "short", "structure": "vertical", "expiry": "12/4",
        "qty": 15, "strikes": [7310, 7325], "pnl": 1275.0}
out = ji._normalise(dict(CARD))
rows = out.get("positions") or []
check("the single card synthesizes one row", len(rows), 1)
if rows:
    check("the row carries the mark", rows[0].get("pnl"), 1275.0)
    check("the row carries the strikes", rows[0].get("strikes"), [7310.0, 7325.0])
    check("the row carries the size", rows[0].get("qty"), 15)
    check("the row carries the expiry", rows[0].get("expiry"), "12/4")

print("D244 — the other shapes are untouched")
multi = ji._normalise({"positions": [
    {"underlying": "SPX", "strikes": [7400], "qty": -2, "pnl": 580.0},
    {"underlying": "SPX", "strikes": [7415], "qty": 2, "pnl": -35.0}]})
check("the multi-row screen keeps its rows", len(multi.get("positions") or []), 2)
ticket = ji._normalise({"underlying": "SPX", "strikes": [750],
                        "credit": 23.0, "qty": 1})
check("the entry ticket (no pnl) synthesizes nothing",
      ticket.get("positions"), None)
nopnl = ji._normalise({"underlying": "SPX", "pnl": 1275.0})
check("the bare pnl (no strikes) synthesizes nothing",
      nopnl.get("positions"), None)

print("D244 — the synthesized row feeds the book snapshot")
SNAPS = []
jp._save_book = lambda book: None
jp.ledger_row = lambda r: SNAPS.append(r)
jp.push = lambda t, s: None

class _Pos:
    def __init__(self, **kw):
        self.__dict__.update(kw)
        self.is_open = True
        self.marks = []
        self.note = ""
        self.qty_remaining = kw.get("qty")

class _Book:
    def __init__(self):
        self.positions = {}
    def open(self, mid, ts, **kw):
        p = _Pos(**kw)
        self.positions[str(mid)] = p
        return p

jp._load_book = lambda: _Book()
res = jp.portfolio_capture(out, "4925", {})
check("the capture books the mark", (res or {}).get("total_pnl"), 1275.0)
check("the SNAPSHOT row lands", any(r.get("event") == "SNAPSHOT"
                                    for r in SNAPS), True)

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
