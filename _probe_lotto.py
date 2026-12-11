"""Probe: why does open_multileg_tradier not place the lotto card?"""
import james_pipe as jp

jp.save_state = lambda st: None
_SPOTS = {"SPXW": 7700.0, "SPX": 7700.0, "SPX500": 7700.0, "QQQ": 700.0}
jp._under_quote = lambda u: _SPOTS.get(str(u or "").upper())
jp._listed = lambda u, e, r, k: (True, False, None)
jp.spread_credit_mid = lambda u, e, l: None
jp.park_signal = lambda card, mid, text, why: print("   [PARK]", mid, "->", why)
jp.ledger_row = lambda row: print("   [LEDGER]", row.get("event"), row.get("reason"))
jp.log = lambda m: print("   [LOG]", m)
jp.push = lambda t, s: print("   [PUSH]", t)

PLACED = []


class _FakeTradier:
    def place(self, rec):
        PLACED.append(rec)
        print("   [PLACE]", rec)
        class R:
            ok = True
            order_id = "TESTORDER"
            venue = "tradier"
            reason = "stub"
            fill_price = None
        return R()

    def order_fill(self, oid):
        return "filled", 3.0

    def cancel(self, oid):
        return True, "cancelled"

    def close(self, *a, **k):
        class R:
            ok = True
            order_id = "TESTCLOSE"
            venue = "tradier"
            reason = "stub"
            fill_price = None
        return R()


jp._TRADIER_INST = _FakeTradier()
jp.bbc = lambda: type("B", (), {"get_quote": staticmethod(lambda inst: 7545.0)})()

TLOT = "Spx lotto 50/60 bull puts for today- take small"
stL = {"seen_msg": {}, "open": {}, "closed": {}, "alerts_today": 0}
normL = {"instrument": "SPX", "direction": "long", "entry": None, "spread": None,
         "confidence": 50, "horizon": "day", "rationale": "lotto", "qty": 5}
jp.open_multileg_tradier(normL, TLOT, "914", stL)
print("PLACED:", len(PLACED))
for r in PLACED:
    print("  legs:", [(l.strike, l.action) for l in r.legs], "qty:", r.qty,
          "dir:", r.direction, "expiry:", getattr(r, "expiry", None))
