"""alpaca_exec.py — the Alpaca PAPER options executor (the failover venue).

Tradier's sandbox died its last day rejecting closes (D201) and the user
opened the backup: Alpaca paper, options level 3 (spreads approved),
$100k options buying power, the keys in the AMD-Executor .env. This is
the same surface as the Tradier adapter (place/close/cancel/quote) so the
pipe flips with one config key ("option_venue": "alpaca").

The OCC symbol builder is ported from the user's own reference
(F:\\Projects on Trading\\Telegram-AMD-Executor\\executor.py — the format
that account uses successfully). Multi-leg structures submit per-leg (the
legging risk is accepted on the EMERGENCY lane; the primary venue places
atomically).

Run: python alpaca_exec.py --probe   (a read-only account/clock check)
"""
import json
import pathlib
import re
import sys
import time
import urllib.request

ENV_PATH = pathlib.Path(r"F:\Projects on Trading\Telegram-AMD-Executor\.env")
BASE = "https://paper-api.alpaca.markets/v2"
DATA = "https://data.alpaca.markets"

# D203 (2026-12-01): the ticker guard — Alpaca does not offer the INDEX
# options (the CBOE roots). Those cannot fail over and stay the manual
# class; equity/ETF roots (GS/PDD/UNG/SPY/QQQ/IWM...) trade fine. The
# adapter says so plainly instead of generating reject spam.
ALPACA_UNTRADED = {"SPX", "SPXW", "SPX500", "SPXPM", "RUT", "RUTW",
                   "NDX", "NDXW", "US2000", "VIX"}

def _split_ids(oid):
    """D291 (2026-12-11): multi-leg placements book a comma-joined id list;
    GET /orders/id1,id2 and DELETE /orders/id1,id2 both 404 — which looped the
    D137 reprice forever and made every multileg fill invisible. Fan out."""
    return [x.strip() for x in str(oid or "").split(",") if x.strip()]


Cols = None  # (unused; kept for import compatibility)


def build_occ_symbol(root: str, expiry: str, option_type: str,
                     strike: float) -> str:
    """<ROOT><YYMMDD><C|P><strike*1000 as 08d> — the Alpaca OCC format
    (the AMD-Executor reference; the wrong padding had every order
    rejected there once)."""
    yymmdd = str(expiry).replace("-", "")[2:8]
    ot = str(option_type).lower()[:1]
    ot = "c" if ot == "c" else "p"
    strike_int = int(round(float(strike) * 1000))
    return f"{root}{yymmdd}{ot.upper()}{strike_int:08d}"


def _creds():
    env = {}
    try:
        for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, _, v = line.partition("=")
                env[k.strip()] = v.strip()
    except Exception:
        pass
    return env.get("ALPACA_API_KEY"), env.get("ALPACA_SECRET_KEY")


class AlpacaOptionsExecutor:
    venue = "alpaca"

    def __init__(self):
        self.key, self.sec = _creds()

    def _call(self, method, path, body=None, data_host=False):
        H = {"APCA-API-KEY-ID": self.key or "",
             "APCA-API-SECRET-KEY": self.sec or "",
             "Accept": "application/json"}
        data = json.dumps(body).encode() if body is not None else None
        if data is not None:
            H["Content-Type"] = "application/json"
        req = urllib.request.Request((DATA if data_host else BASE) + path,
                                     data=data, headers=H, method=method)
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                raw = r.read()
                return {"ok": True, "status": r.status,
                        "data": json.loads(raw) if raw else None}
        except urllib.error.HTTPError as e:
            try:
                detail = json.loads(e.read() or b"{}")
            except Exception:
                detail = {}
            return {"ok": False, "status": e.code,
                    "data": detail,
                    "reason": str(detail.get("message") or detail) [:200]}
        except Exception as e:
            return {"ok": False, "status": 0, "reason":
                    f"{type(e).__name__}: {e}"[:200]}

    def _submit(self, symbol, side, qty, limit=None, tif="day"):
        # D284 (2026-12-11): the TIF is caller-controlled — the take-profit
        # orders (the D266 overnight rule) ride GTC or they die at the bell
        # (the 12-10 morning flag: the TPOs expired while the winners rode).
        body = {"symbol": symbol, "qty": str(qty), "side": side,
                "type": "limit" if limit else "market",
                "time_in_force": tif or "day"}
        if limit:
            body["limit_price"] = str(limit)
        return self._call("POST", "/orders", body)

    def place(self, rec) -> "ExecResult":
        """Single-leg = one order; multi-leg = per-leg with the BUY wing
        FIRST (D269, 2026-12-09: as the PRIMARY venue the per-leg lane
        broke every spread — the sell leg went out uncovered first and the
        account rejected it ("not eligible to trade uncovered"); the whole
        bread-and-butter class died in one line). The buy legs open the
        defined-risk wing BEFORE the sell leg is placed: the venue sees a
        COVERED short, and a partial-fill race leaves us holding the long
        wing (the defined-risk side), never a naked short. The atomic
        combo order is the Wednesday enhancement; the ordering is the
        fail-safe now."""
        import james_exec as je
        legs = [l for l in (getattr(rec, "legs", None) or [])
                if getattr(l, "strike", None)]
        # the buy side first — the covered ordering (D269)
        legs.sort(key=lambda l: (0 if str(getattr(l, "action", "") or
                                          "").lower()[:1] == "b" else 1))
        if not legs:
            return je.ExecResult(ok=False, venue=self.venue,
                                 reason="no legs on record")
        expiry = (getattr(rec, "expiry", "") or "").replace("-", "")
        if not expiry:
            return je.ExecResult(ok=False, venue=self.venue,
                                 reason="no expiry on record")
        root = (getattr(rec, "underlying", "") or
                getattr(rec, "symbol", "") or "").upper()
        # D205 (2026-12-02): the D203 blocklist was WRONG — Alpaca accepted
        # SPXW261204C07335000 overnight (a live order, canceled later) and
        # the guard blocked 5 legitimate entries. The VENUE decides: attempt
        # the order and let its reject (with the D201 backoff) tell the
        # truth. The advisory note flags the index roots for awareness only.
        _note = " [index root — verify the venue accepts it]" \
            if root in ALPACA_UNTRADED else ""
        direction = (getattr(rec, "direction", "") or "long").lower()
        limit = abs(getattr(rec, "credit", 0) or 0) or None
        # D287: the entry TIF rides the record — the runway class rests GTC
        # (the market decides the fill), the rest keep the day form.
        _tif = (getattr(rec, "tif", None) or getattr(rec, "duration", None)
                or "day")
        # D290 (2026-12-11): the ATOMIC package — one mleg order, one signed
        # net limit (positive = debit, negative = credit). The per-leg lane
        # below is the fallback only (a leg can die alone there — that is the
        # defect this replaces).
        if len(legs) > 1 and limit:
            _mleg = self._submit_mleg(root, expiry, legs, rec, direction,
                                      limit, _tif, _note)
            if _mleg is not None:
                return _mleg
        ids, errs = [], []
        for l in legs:
            act = (getattr(l, "action", "buy") or "buy").lower()[:1]
            right = (getattr(l, "right", "call") or "c").lower()[:1]
            sym = build_occ_symbol(root, expiry, right, float(l.strike))
            side = "buy" if act == "b" else "sell"
            qty = int(getattr(l, "qty", 0) or getattr(rec, "qty", 1) or 1)
            if len(legs) > 1:
                # D290: the per-leg FALLBACK limit comes from the leg's own
                # NBBO (buy: up to 10% over ask; sell: down to 10% under bid)
                # — never the package net (a cheap leg with the net limit can
                # never fill: the 7075C-at-8.00 class). No quote = fail-closed.
                _b, _a = self._nbbo(sym)
                if not (_b and _a):
                    return je.ExecResult(
                        ok=False, venue=self.venue,
                        reason=f"D290 no leg quote for {sym} — refused "
                               f"(fail-closed)")
                _ll = round(float(_a) * 1.10, 2) if side == "buy" \
                    else round(float(_b) * 0.90, 2)
            else:
                _ll = limit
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
                             reason="; ".join(errs)[:200] or "no order placed")

    def _submit_mleg(self, root, expiry, legs, rec, direction, limit, tif,
                     note=""):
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
                reason=f"mleg atomic package placed ({len(mlegs)} legs) "
                       f"{yymmdd}{note}")
        _why = str(r.get("reason") or "")
        if "mleg" in _why.lower() or "order_class" in _why.lower() \
                or "multi" in _why.lower() or "leg" in _why.lower():
            return None                       # venue refused the class — fall back
        return je.ExecResult(ok=False, venue=self.venue,
                             reason=f"mleg refused: {_why[:160]}")

    def _submit_mleg_close(self, trade, legs, qty, limit_price, tif):
        import james_exec as je
        if len(legs) > 4:
            return None
        root = (trade.get("opt_underlying") or trade.get("symbol")
                or trade.get("instrument") or "").upper()
        exp = str(trade.get("expiry") or trade.get("opt_expiry")
                  or "").replace("-", "")
        mlegs = []
        for l in legs:
            if isinstance(l, dict):
                k, r, a = l.get("strike"), l.get("right"), l.get("action")
            else:
                k, r, a = l[0], l[1], l[2]
            sym = build_occ_symbol(root, exp, r, float(k))
            side = "sell" if str(a).lower()[:1] == "b" else "buy"
            mlegs.append({
                "symbol": sym, "side": side, "ratio_qty": "1",
                "position_intent": ("buy_to_close" if side == "buy"
                                    else "sell_to_close")})
        # the net limit sign: a credit structure closes with a DEBIT (pay),
        # a debit structure closes with a CREDIT (collect) — the docs'
        # positive=debit convention.
        _lp = (abs(limit_price)
               if str(trade.get("direction") or "long").lower() != "long"
               else -abs(limit_price))
        body = {"order_class": "mleg",
                "qty": str(int(qty or trade.get("qty") or 1)),
                "limit_price": str(round(_lp, 2)), "type": "limit",
                "time_in_force": tif or "day", "legs": mlegs}
        r = self._call("POST", "/orders", body)
        if r["ok"]:
            oid = (r.get("data") or {}).get("id")
            return je.ExecResult(
                ok=True, venue=self.venue, order_id=str(oid),
                reason=f"mleg atomic close placed ({len(mlegs)} legs)")
        _why = str(r.get("reason") or "")
        if "mleg" in _why.lower() or "order_class" in _why.lower() \
                or "multi" in _why.lower() or "leg" in _why.lower():
            return None
        return je.ExecResult(ok=False, venue=self.venue,
                             reason=f"mleg close refused: {_why[:160]}")

    def close(self, trade, limit_price=None, qty=None, tif="day"):
        import james_exec as je
        legs = [l for l in (trade.get("legs") or [])
                if (l[0] if not isinstance(l, dict) else l.get("strike"))]
        if not legs:
            # D205 (2026-12-02): the single-option close — the GS class has
            # no legs list (the opt_id form). "no legs to close" left the
            # close retry-looping all night (the ALERT spam).
            opt = str(trade.get("opt_id") or "")
            if opt:
                parts = opt.split()
                if len(parts) >= 2:
                    root = parts[0]
                    rest = parts[1]
                    m = re.match(r"(\d{2})(\d{2})(\d{2})([CP])([\d.]+)$", rest)
                    if m:
                        yymmdd = m.group(1) + m.group(2) + m.group(3)
                        # the opt_id's strike field is ALREADY the OCC
                        # 8-digit strike*1000 — use it raw
                        sym = f"{root}{yymmdd}{m.group(4)}{m.group(5)}"
                        side = ("sell" if str(trade.get("direction") or "long")
                                .lower() == "long" else "buy")
                        r = self._submit(sym, side,
                                         qty or trade.get("qty") or 1,
                                         limit_price, tif=tif)
                        if r["ok"]:
                            return je.ExecResult(
                                ok=True, venue=self.venue,
                                order_id=str((r.get("data") or {}).get("id")),
                                reason="the single-option close placed")
                        return je.ExecResult(ok=False, venue=self.venue,
                                             reason=str(r.get("reason"))[:120])
            return je.ExecResult(ok=False, venue=self.venue,
                                 reason="no legs to close")
        ids, errs = [], []
        # D269: the covered ordering on the EXIT side too — the buy-back
        # of the short wing FIRST (the cover), the sell of the long wing
        # after. The message-order exit would send the naked sell first.
        legs = sorted(legs, key=lambda l: (
            0 if str((l.get("action") if isinstance(l, dict) else l[2])
                     or "").lower()[:1] == "s" else 1))
        # D305/D290 (2026-12-11): the ATOMIC close — one mleg order, one net
        # limit (positive = debit: a credit structure's buy-back is a debit).
        # The per-leg lane below re-arms the naked-wing race on exits (the
        # capped buy-back rests while the market sell fills).
        if len(legs) > 1 and limit_price:
            _mleg = self._submit_mleg_close(trade, legs, qty, limit_price, tif)
            if _mleg is not None:
                return _mleg
        for l in legs:
            if isinstance(l, dict):
                k, r, a = l.get("strike"), l.get("right"), l.get("action")
            else:
                k, r, a = l[0], l[1], l[2]
            root = (trade.get("opt_underlying") or trade.get("symbol")
                    or trade.get("instrument") or "").upper()
            exp = str(trade.get("expiry") or trade.get("opt_expiry")
                      or "").replace("-", "")
            sym = build_occ_symbol(root, exp, r, float(k))
            side = "sell" if str(a).lower()[:1] == "b" else "buy"
            # D285 (2026-12-11): the close's per-leg limits — the net cap
            # belongs to the BUY-to-close wing only; a SELL-to-close wing
            # sharing the net limit never fills (the TPO case: the market
            # pays 2.5 where the net line says 5.36).
            _leg_limit = limit_price if side == "buy" else None
            res = self._submit(sym, side, qty or trade.get("qty") or 1,
                               _leg_limit, tif=tif)
            if res["ok"]:
                ids.append(str((res.get("data") or {}).get("id")))
            else:
                errs.append(f"{sym}: {res.get('reason')}")
        if ids and not errs:
            return je.ExecResult(ok=True, venue=self.venue,
                                 order_id=",".join(ids),
                                 reason="close order(s) placed")
        return je.ExecResult(ok=bool(ids), venue=self.venue,
                             order_id=",".join(ids) or None,
                             reason="; ".join(errs)[:200] or "closed")

    def cancel(self, order_id):
        # D291: a composite id 404s — fan out per leg; ok=True only when
        # EVERY leg reached a terminal cancel (a filled leg's cancel fails and
        # the D173 re-verify then books the fill — the correct dance).
        oks, whys = [], []
        for _oid in _split_ids(order_id):
            r = self._call("DELETE", f"/orders/{_oid}")
            oks.append(bool(r["ok"]))
            if not r["ok"]:
                whys.append(str(r.get("reason", ""))[:80])
        return (all(oks) if oks else False), "; ".join(whys)[:200]

    def order_quantity(self, order_id):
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
        return min(qs) or None

    def order_fill(self, order_id):
        """D262 (2026-12-09): the fill truth the pipe's reconcile reads.
        The venue switch to Alpaca (D202) left this interface unimplemented
        — every fill recheck raised AttributeError and the swallow returned
        (None, None), so the rows aged as 'pending_entry' forever and the
        P&L column stayed blank (the morning review's "unknown column").
        Contract: (status, abs(avg_fill_price) | None), (None, None) on
        failure — same as the Tradier executor."""
        ids = _split_ids(order_id)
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
        return (statuses[0] if statuses else ""), None

    def leg_fills(self, order_id):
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
        """D262: the equity order leg (the pipe's place_stock contract)."""
        import james_exec as je
        r = self._submit(symbol, side, qty)
        d = (r.get("data") or {})
        oid = d.get("id")
        if r.get("ok") and oid:
            return je.ExecResult(ok=True, order_id=str(oid),
                                 venue=getattr(self, "venue", "alpaca"),
                                 reason=f"Alpaca stock order {oid} placed")
        return je.ExecResult(ok=False,
                             venue=getattr(self, "venue", "alpaca"),
                             reason=(r.get("reason")
                                     or f"Alpaca rejected: {str(d)[:100]}"))

    def quote_stock(self, sym):
        r = self._call("GET", f"/stocks/{sym}/quotes/latest")
        try:
            q = (r.get("data") or {}).get("quote") or {}
            return float(q.get("bp") or q.get("ap") or 0) or None
        except Exception:
            return None


def probe():
    ex = AlpacaOptionsExecutor()
    a = ex._call("GET", "/account")
    d = a.get("data") or {}
    print("account:", d.get("status"), "| options level:",
          d.get("options_trading_level"), "| options BP:",
          d.get("options_buying_power"))
    c = ex._call("GET", "/clock")
    print("clock:", (c.get("data") or {}).get("is_open"))
    print("probe:", "OK" if a["ok"] else f"FAILED {a.get('reason')}")
    return 0 if a["ok"] else 1


if __name__ == "__main__":
    if "--probe" in sys.argv:
        raise SystemExit(probe())
    print(__doc__)
