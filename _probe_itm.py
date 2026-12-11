"""Probe: why 'itm: debit spread not gated' fails (expects 1 placed)."""
import james_pipe as jp

jp.save_state = lambda st: None
_SPOTS = {"SPX": 7600.0, "SPXW": 7600.0, "SPX500": 7600.0}
jp._under_quote = lambda u: _SPOTS.get(str(u or "").upper())
jp._listed = lambda u, e, r, k: (True, False, None)
jp.spread_credit_mid = lambda u, e, l: None
jp.park_signal = lambda card, mid, text, why: print("   [PARK]", mid, "->", why)
jp.ledger_row = lambda row: print("   [LEDGER]", row.get("event"), "|", row.get("reason"))
jp.log = lambda m: print("   [LOG]", m)
jp.push = lambda t, s: print("   [PUSH]", t)

PLACED = []


class _FakeTradier:
    def place(self, rec):
        PLACED.append(rec)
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

jp.open_multileg_tradier({"instrument": "SPX", "direction": "short", "entry": 9.4,
                          "spread": {"type": "debit", "legs": [
                              {"action": "sell", "strike": 7600.0, "right": "call"},
                              {"action": "buy", "strike": 7590.0, "right": "call"}]},
                          "confidence": 60, "horizon": "day", "rationale": "x"},
                         "Sell SPX 7600C n Buy 7590C for 9.4 - Debit Spread",
                         "933", {"seen_msg": {}, "open": {}, "closed": {}, "alerts_today": 0})
print("PLACED:", len(PLACED))
