# -*- coding: utf-8 -*-
"""patch_d291a.py — the ADAPTER battery (2026-12-11 full-stack scan).

Fixes in alpaca_exec.py:
- D291/D312 (the live storm): comma-joined multi-leg order ids 404 on every
  GET/DELETE — cancel always failed (the D137 loop re-fired forever) and every
  multileg close/TPO fill was invisible. All venue calls now fan out per-leg.
- D293/D317: "FILLED in status" reads PARTIALLY_FILLED as filled — the
  aggregate now returns 'filled' only when EVERY leg filled.
- D290: multi-leg packages place as ONE atomic mleg order (order_class=mleg,
  up to 4 legs, one signed net limit: positive = debit, negative = credit).
  The per-leg fallback keeps D269 ordering + per-leg limits from the leg's own
  NBBO (never the package net — the unfillable-limit defect), and a partial
  fallback placement is UNWOUND immediately (all-or-nothing semantics).
"""
import ast
import pathlib

P = pathlib.Path(__file__).parent / "alpaca_exec.py"
src = P.read_text(encoding="utf-8")
orig = src


def sub(anchor, repl, label):
    global src
    n = src.count(anchor)
    assert n == 1, f"{label}: anchor count {n} != 1"
    src = src.replace(anchor, repl, 1)
    print(f"OK  {label}")


# ------------------------------------------------- 1. id split + quotes
HELPERS = '''def _split_ids(oid):
    """D291 (2026-12-11): multi-leg placements book a comma-joined id list;
    GET /orders/id1,id2 and DELETE /orders/id1,id2 both 404 — which looped the
    D137 reprice forever and made every multileg fill invisible. Fan out."""
    return [x.strip() for x in str(oid or "").split(",") if x.strip()]


Cols = None  # (unused; kept for import compatibility)'''

sub('Cols = None  # (unused; kept for import compatibility)',
    HELPERS, "helpers (_split_ids)")

DATA_HOST = '''ENV_PATH = pathlib.Path(r"F:\\Projects on Trading\\Telegram-AMD-Executor\\.env")
BASE = "https://paper-api.alpaca.markets/v2"
DATA = "https://data.alpaca.markets"'''

sub('ENV_PATH = pathlib.Path(r"F:\\Projects on Trading\\Telegram-AMD-Executor\\.env")\nBASE = "https://paper-api.alpaca.markets/v2"',
    DATA_HOST, "data host constant")

# ------------------------------------------------- 2. cancel fan-out
sub('''    def cancel(self, order_id):
        r = self._call("DELETE", f"/orders/{order_id}")
        return bool(r["ok"]), r.get("reason", "")''',
    '''    def cancel(self, order_id):
        # D291: a composite id 404s — fan out per leg; ok=True only when
        # EVERY leg reached a terminal cancel (a filled leg's cancel fails and
        # the D173 re-verify then books the fill — the correct dance).
        oks, whys = [], []
        for _oid in _split_ids(order_id):
            r = self._call("DELETE", f"/orders/{_oid}")
            oks.append(bool(r["ok"]))
            if not r["ok"]:
                whys.append(str(r.get("reason", ""))[:80])
        return (all(oks) if oks else False), "; ".join(whys)[:200]''',
    "cancel fan-out")

# ------------------------------------------------- 3. order_quantity min
sub('''    def order_quantity(self, order_id):
        r = self._call("GET", f"/orders/{order_id}")
        if not r["ok"]:
            return None
        d = r.get("data") or {}
        return float(d.get("filled_qty") or 0) or None''',
    '''    def order_quantity(self, order_id):
        # D291: composite ids fan out; a package's safely-closed size is the
        # MINIMUM filled across its legs (an uneven fill is a broken structure).
        qs = []
        for _oid in _split_ids(order_id):
            r = self._call("GET", f"/orders/{_oid}")
            if not r["ok"]:
                return None
            d = r.get("data") or {}
            qs.append(float(d.get("filled_qty") or 0))
        if not qs:
            return None
        return min(qs) or None''',
    "order_quantity fan-out")

# ------------------------------------------------- 4. order_fill aggregate
sub('''        r = self._call("GET", f"/orders/{order_id}")
        if not r["ok"]:
            return None, None
        d = r.get("data") or {}
        try:
            px = d.get("filled_avg_price")
            px = abs(float(px)) if px else None
        except (TypeError, ValueError):
            px = None
        return str(d.get("status") or ""), px''',
    '''        ids = _split_ids(order_id)
        if not ids:
            return None, None
        if len(ids) == 1:
            r = self._call("GET", f"/orders/{ids[0]}")
            if not r["ok"]:
                return None, None
            d = r.get("data") or {}
            try:
                px = d.get("filled_avg_price")
                px = abs(float(px)) if px else None
            except (TypeError, ValueError):
                px = None
            return str(d.get("status") or ""), px
        # D291/D290: PACKAGE semantics — 'filled' only when EVERY leg filled;
        # the price is the signed net premium per contract (sell - buy:
        # positive = credit). Callers book abs() and sign-check vs direction.
        net, n_filled, statuses = 0.0, 0, []
        for _oid in ids:
            r = self._call("GET", f"/orders/{_oid}")
            if not r["ok"]:
                return None, None
            d = r.get("data") or {}
            statuses.append(str(d.get("status") or ""))
            if str(d.get("status") or "") == "filled":
                n_filled += 1
                try:
                    _px = float(d.get("filled_avg_price") or 0)
                except (TypeError, ValueError):
                    _px = 0.0
                net += _px if str(d.get("side") or "") == "sell" else -_px
        if n_filled == len(ids):
            return "filled", net
        if n_filled:
            return "partially_filled", net
        return (statuses[0] if statuses else ""), None''',
    "order_fill package aggregate")

# ------------------------------------------------- 5. leg_fills detail
sub('''    def place_stock(self, symbol, side, qty):
        """D262: the equity order leg (the pipe's place_stock contract)."""''',
    '''    def leg_fills(self, order_id):
        """D290: per-leg fill truth for the broken-structure reader —
        [(symbol, side, filled_qty, avg_price, status)] in leg order."""
        out = []
        for _oid in _split_ids(order_id):
            r = self._call("GET", f"/orders/{_oid}")
            if not r["ok"]:
                return None
            d = r.get("data") or {}
            try:
                _px = d.get("filled_avg_price")
                _px = float(_px) if _px not in (None, "") else None
            except (TypeError, ValueError):
                _px = None
            out.append((str(d.get("symbol") or ""), str(d.get("side") or ""),
                        float(d.get("filled_qty") or 0), _px,
                        str(d.get("status") or "")))
        return out

    def _nbbo(self, sym):
        """(bid, ask) from the DATA host; (None, None) if unavailable."""
        try:
            r = self._call("GET", f"/v1beta1/options/quotes?symbols={sym}"
                                  f"&feed=indicative&limit=1", data_host=True)
            q = ((r.get("data") or {}).get("quotes") or {}).get(sym) or {}
            b = float(q.get("bp") or 0) or None
            a = float(q.get("ap") or 0) or None
            return b, a
        except Exception:
            return None, None

    def place_stock(self, symbol, side, qty):
        """D262: the equity order leg (the pipe's place_stock contract)."""''',
    "leg_fills + _nbbo")

# _call gains a data_host switch
sub('''    def _call(self, method, path, body=None):
        H = {"APCA-API-KEY-ID": self.key or "",
             "APCA-API-SECRET-KEY": self.sec or "",
             "Accept": "application/json"}
        data = json.dumps(body).encode() if body is not None else None
        if data is not None:
            H["Content-Type"] = "application/json"
        req = urllib.request.Request(BASE + path, data=data, headers=H,
                                     method=method)''',
    '''    def _call(self, method, path, body=None, data_host=False):
        H = {"APCA-API-KEY-ID": self.key or "",
             "APCA-API-SECRET-KEY": self.sec or "",
             "Accept": "application/json"}
        data = json.dumps(body).encode() if body is not None else None
        if data is not None:
            H["Content-Type"] = "application/json"
        req = urllib.request.Request((DATA if data_host else BASE) + path,
                                     data=data, headers=H, method=method)''',
    "_call data_host switch")

# ------------------------------------------------- 6. place(): mleg first
sub('''        direction = (getattr(rec, "direction", "") or "long").lower()
        limit = abs(getattr(rec, "credit", 0) or 0) or None
        ids, errs = [], []
        # D287: the entry TIF rides the record — the runway class rests GTC
        # (the market decides the fill), the rest keep the day form.
        _tif = getattr(rec, "tif", None) or "day"
        for l in legs:''',
    '''        direction = (getattr(rec, "direction", "") or "long").lower()
        limit = abs(getattr(rec, "credit", 0) or 0) or None
        # D287: the entry TIF rides the record — the runway class rests GTC
        # (the market decides the fill), the rest keep the day form.
        _tif = getattr(rec, "tif", None) or "day"
        # D290 (2026-12-11): the ATOMIC package — one mleg order, one signed
        # net limit (positive = debit, negative = credit). The per-leg lane
        # below is the fallback only (a leg can die alone there — that is the
        # defect this replaces).
        if len(legs) > 1 and limit:
            _mleg = self._submit_mleg(root, expiry, legs, rec, direction,
                                      limit, _tif)
            if _mleg is not None:
                return _mleg
        ids, errs = [], []
        for l in legs:''',
    "place(): mleg first")

sub('''            r = self._submit(sym, side, qty, limit, tif=_tif)
            if r["ok"]:
                oid = (r.get("data") or {}).get("id")
                ids.append(str(oid))
            else:
                errs.append(f"{sym}: {r.get('reason')}")
        if ids and not errs:
            return je.ExecResult(ok=True, venue=self.venue,
                                 order_id=",".join(ids),
                                 reason=f"{len(ids)} leg order(s) placed"
                                        f"{_note}")
        return je.ExecResult(ok=bool(ids), venue=self.venue,
                             order_id=",".join(ids) or None,
                             reason="; ".join(errs)[:200] or "placed")''',
    '''            # D290: the per-leg FALLBACK limit comes from the leg's own
            # NBBO (buy: up to 10% over ask; sell: down to 10% under bid) —
            # never the package net (a cheap leg with the net limit can never
            # fill: the 7075C-at-8.00 class). No quote = fail-closed.
            _b, _a = self._nbbo(sym)
            if not (_b and _a):
                return je.ExecResult(
                    ok=False, venue=self.venue,
                    reason=f"D290 no leg quote for {sym} — refused (fail-closed)")
            _ll = round(float(_a) * 1.10, 2) if side == "buy" \\
                else round(float(_b) * 0.90, 2)
            r = self._submit(sym, side, qty, _ll, tif=_tif)
            if r["ok"]:
                oid = (r.get("data") or {}).get("id")
                ids.append(str(oid))
            else:
                errs.append(f"{sym}: {r.get('reason')}")
        if ids and not errs:
            return je.ExecResult(ok=True, venue=self.venue,
                                 order_id=",".join(ids),
                                 reason=f"{len(ids)} leg order(s) placed"
                                        f"{_note}")
        if ids and errs:
            # D290: a PARTIAL per-leg placement is a broken structure —
            # unwind what placed (all-or-nothing) and refuse the entry.
            for _oid in ids:
                try:
                    self.cancel(_oid)
                except Exception:
                    pass
            return je.ExecResult(
                ok=False, venue=self.venue,
                reason=("BROKEN STRUCTURE — partial placement unwound: "
                        + "; ".join(errs)[:160]))
        return je.ExecResult(ok=False, venue=self.venue,
                             reason="; ".join(errs)[:200] or "no order placed")''',
    "place(): leg-quote limits + partial unwind")

# ------------------------------------------------- 7. _submit_mleg
sub('''    def close(self, trade, limit_price=None, qty=None, tif="day"):''',
    '''    def _submit_mleg(self, root, expiry, legs, rec, direction, limit, tif):
        """D290: the atomic multi-leg option order (order_class=mleg, <=4 legs,
        ONE net limit: positive = debit / negative = credit). Returns the
        ExecResult on a definitive answer, None to fall back per-leg."""
        import james_exec as je
        if len(legs) > 4:
            return None                       # beyond mleg — fall back
        yymmdd = str(expiry).replace("-", "")[2:8]
        mlegs = []
        for l in legs:
            act = (getattr(l, "action", "buy") or "buy").lower()[:1]
            right = (getattr(l, "right", "call") or "c").lower()[:1]
            sym = build_occ_symbol(root, expiry, right, float(l.strike))
            side = "buy" if act == "b" else "sell"
            mlegs.append({
                "symbol": sym, "side": side, "ratio_qty": "1",
                "position_intent": ("buy_to_open" if side == "buy"
                                    else "sell_to_open")})
        _lp = -abs(limit) if str(direction).lower() != "long" else abs(limit)
        body = {"order_class": "mleg", "qty": str(int(
                    getattr(rec, "qty", 1) or 1)),
                "limit_price": str(round(_lp, 2)), "type": "limit",
                "time_in_force": tif or "day", "legs": mlegs}
        r = self._call("POST", "/orders", body)
        if r["ok"]:
            oid = (r.get("data") or {}).get("id")
            return je.ExecResult(
                ok=True, venue=self.venue, order_id=str(oid),
                reason=f"mleg atomic package placed ({len(mlegs)} legs) {yymmdd}")
        _why = str(r.get("reason") or "")
        if "mleg" in _why.lower() or "order_class" in _why.lower() \\
                or "multi" in _why.lower() or "leg" in _why.lower():
            return None                       # venue refused the class — fall back
        return je.ExecResult(ok=False, venue=self.venue,
                             reason=f"mleg refused: {_why[:160]}")

    def close(self, trade, limit_price=None, qty=None, tif="day"):''',
    "_submit_mleg")

ast.parse(src)
P.write_text(src, encoding="utf-8")
print(f"\\nWROTE {P}  ({len(src) - len(orig):+d} chars)")
