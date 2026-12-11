# -*- coding: utf-8 -*-
"""patch_d292.py — the P1 battery (2026-12-11 full-stack scan).

- D295 (exec): the TIF never reached the venue — the pipe sets rec.duration
  while alpaca_exec reads rec.tif, so every "GTC" entry/TPO placed DAY and
  died at the bell; the Tradier close ignored tif entirely (getattr on a
  dict). One canonical TIF, both adapters.
- D296 (exec): the D257 judge/reprice is long-only — resting SHORT singles
  get skip-murdered (mk < stop is their healthy state) or re-placed as LONG
  buys. Direction-branched (the repo's own 0.85/1.15 convention).
- D299 (state): the exit-precedence route records claims only for
  cls == "prediction" — the trim+claim case ('Take 50% ... should make
  100%') loses its scoring row (the D289 mirror).
- D294 (state): close_option has no pending_close dedupe — a second exit on
  an opt row with a resting close books PnL 0 and retires the row while the
  real close LMT still works (the exit-dedupe hole, live-unverified x523).
- D321/D322 (booking): day_close_report froze DAY_START to 2026-11-30 (the
  evening report aggregated everything since), applied the credit formula to
  every legs row, and marked marks-less rows flat-at-cost.
"""
import ast
import pathlib

HERE = pathlib.Path(__file__).parent


def sub(path, anchor, repl, label, all=False):
    src = path.read_text(encoding="utf-8")
    n = src.count(anchor)
    if not all:
        assert n == 1, f"{label}: anchor count {n} != 1"
    else:
        assert n >= 1, f"{label}: anchor not found"
    src = src.replace(anchor, repl) if all else src.replace(anchor, repl, 1)
    ast.parse(src)
    path.write_text(src, encoding="utf-8")
    print(f"OK  {label} ({n} site(s)) -> {path.name}")


# ------------------------------------------------- A. alpaca fixes
AX = HERE / "alpaca_exec.py"
sub(AX,
    '        _tif = getattr(rec, "tif", None) or "day"',
    '''        _tif = (getattr(rec, "tif", None) or getattr(rec, "duration", None)
                or "day")''',
    "alpaca: tif reads duration too")

# A2. a SINGLE leg's called credit IS its own limit (the D199 discipline) —
# the NBBO fail-closed rule is for multi-leg fallback legs only.
sub(AX,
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
                else round(float(_b) * 0.90, 2)''',
    '''            if len(legs) > 1:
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
                _ll = round(float(_a) * 1.10, 2) if side == "buy" \\
                    else round(float(_b) * 0.90, 2)
            else:
                _ll = limit''',
    "alpaca: single leg keeps the called limit")

# A3. the mleg reason carries the index-root advisory (the D205 note)
sub(AX,
    '''        if len(legs) > 1 and limit:
            _mleg = self._submit_mleg(root, expiry, legs, rec, direction,
                                      limit, _tif)''',
    '''        if len(legs) > 1 and limit:
            _mleg = self._submit_mleg(root, expiry, legs, rec, direction,
                                      limit, _tif, _note)''',
    "alpaca: pass the index note to mleg")
sub(AX,
    '''    def _submit_mleg(self, root, expiry, legs, rec, direction, limit, tif):''',
    '''    def _submit_mleg(self, root, expiry, legs, rec, direction, limit, tif,
                     note=""):''',
    "alpaca: _submit_mleg note param")
sub(AX,
    '''                reason=f"mleg atomic package placed ({len(mlegs)} legs) {yymmdd}")''',
    '''                reason=f"mleg atomic package placed ({len(mlegs)} legs) "
                       f"{yymmdd}{note}")''',
    "alpaca: mleg reason carries the note")

# A4. D305: the ATOMIC close (the exit-side naked-wing race)
sub(AX,
    '''        legs = sorted(legs, key=lambda l: (
            0 if str((l.get("action") if isinstance(l, dict) else l[2])
                     or "").lower()[:1] == "s" else 1))''',
    '''        legs = sorted(legs, key=lambda l: (
            0 if str((l.get("action") if isinstance(l, dict) else l[2])
                     or "").lower()[:1] == "s" else 1))
        # D305/D290 (2026-12-11): the ATOMIC close — one mleg order, one net
        # limit (positive = debit: a credit structure's buy-back is a debit).
        # The per-leg lane below re-arms the naked-wing race on exits (the
        # capped buy-back rests while the market sell fills).
        if len(legs) > 1 and limit_price:
            _mleg = self._submit_mleg_close(trade, legs, qty, limit_price, tif)
            if _mleg is not None:
                return _mleg''',
    "alpaca: atomic mleg close")

sub(AX,
    '''    def close(self, trade, limit_price=None, qty=None, tif="day"):''',
    '''    def _submit_mleg_close(self, trade, legs, qty, limit_price, tif):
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
        if "mleg" in _why.lower() or "order_class" in _why.lower() \\
                or "multi" in _why.lower() or "leg" in _why.lower():
            return None
        return je.ExecResult(ok=False, venue=self.venue,
                             reason=f"mleg close refused: {_why[:160]}")

    def close(self, trade, limit_price=None, qty=None, tif="day"):''',
    "alpaca: _submit_mleg_close")

# ------------------------------------------------- B. Tradier close tif
JE = HERE / "james_exec.py"
sub(JE, '''    def close(self, trade: dict, limit_price: Optional[float] = None,
              qty: Optional[int] = None) -> ExecResult:''',
    '''    def close(self, trade: dict, limit_price: Optional[float] = None,
              qty: Optional[int] = None, tif: Optional[str] = None) -> ExecResult:''',
    "tradier close: tif param")
sub(JE, 'getattr(trade, "duration", "day")',
    'str(tif or trade.get("duration") or "day")',
    "tradier close: dict-safe duration + tif", all=True)

# ------------------------------------------------- C. pipe fixes
JP = HERE / "james_pipe.py"

# C1. judge: direction-aware stop
sub(JP, '''    if stop and mk < stop:
        return ("SKIP", f"his stop {stop:g} breached at mark {mk:g} "
                        f"— we can't lose the trade", None)''',
    '''    _short = str(t.get("direction") or "").lower() != "long"
    # D296 (2026-12-11): a SHORT's stop sits ABOVE entry — mk < stop is its
    # healthy state; only the mirror (mk > stop) is the breach.
    if stop and ((mk > stop) if _short else (mk < stop)):
        return ("SKIP", f"his stop {stop:g} breached at mark {mk:g} "
                        f"— we can't lose the trade", None)''',
    "judge: direction-aware stop")

# C2. judge: direction-aware collapse + gap + correction
sub(JP, '''        if S and strike and mk < 0.5 * entry:
            otm = ((strike - S) / S) if right == "call" else ((S - strike) / S)
            if otm > 0.25:''',
    '''        if S and strike and ((mk < 0.5 * entry) if not _short
                              else (mk > 1.5 * entry)):
            otm = ((strike - S) / S) if right == "call" else ((S - strike) / S)
            # D296: for a short the death state is the premium DOUBLING into
            # deep ITM (otm reads negative there); for a long it is the
            # collapse into deep OTM.
            if (otm > 0.25) if not _short else (otm < -0.25):''',
    "judge: direction-aware collapse")

sub(JP, '''    if mk > entry * 1.10:
        return ("SKIP", f"gap class: mark {mk:g} is "
                        f"{(mk / entry - 1):.0%} past his {entry:g} — "
                        f"park and verify", None)''',
    '''    if (mk > entry * 1.10) if not _short else (mk < entry * 0.90):
        return ("SKIP", f"gap class: mark {mk:g} ran past his {entry:g} — "
                        f"park and verify", None)''',
    "judge: direction-aware gap class")

sub(JP, '''    if mk > entry * 1.02 and market_open_now():
        return ("CORRECTED", f"the market moved: {entry:g} -> {mk:g} "
                             f"(bounded, never chased)", round(mk, 2))''',
    '''    if ((mk > entry * 1.02) if not _short else (mk < entry * 0.98)) \\
            and market_open_now():
        return ("CORRECTED", f"the market moved: {entry:g} -> {mk:g} "
                             f"(bounded, never chased)", round(mk, 2))''',
    "judge: direction-aware correction")

# C3. reprice stays on its own side
sub(JP, '''        _leg = _L(strike=strike, right=right, action="buy", qty=qty,
                  underlying=t.get("opt_underlying") or t.get("symbol"),
                  expiry=t.get("opt_expiry") or t.get("expiry"))
        # the D139 buffered limit at the corrected price
        _lim = round(float(px) * 1.15, 2)''',
    '''        _short = str(t.get("direction") or "").lower() != "long"
        _leg = _L(strike=strike, right=right,
                  action=("sell" if _short else "buy"), qty=qty,
                  underlying=t.get("opt_underlying") or t.get("symbol"),
                  expiry=t.get("opt_expiry") or t.get("expiry"))
        # the D139 buffered limit at the corrected price (the repo's own
        # 0.85/1.15 convention) — D296: a short re-prices on ITS side
        _lim = round(float(px) * (0.85 if _short else 1.15), 2)''',
    "reprice: direction-aware leg/limit")

sub(JP, '''                  qty=qty, expiry=t.get("expiry"), direction="long",
                  stop=t.get("stop"), targets=list(t.get("targets") or []))''',
    '''                  qty=qty, expiry=t.get("expiry"),
                  direction=("short" if _short else "long"),
                  stop=t.get("stop"), targets=list(t.get("targets") or []))''',
    "reprice: direction field")

# C4. claim mirror on the exit-precedence route
sub(JP, '''        if cls == "prediction":
            # D289 (2026-12-11): a claim routed here by the word 'close' in
            # its MARKET sense ("SPX may close around 7075/7080 today", msg
            # 5112) rowed the event but never reached the scoring ledger —
            # the claim silently lost its settle. The claim SCORES; the exit
            # route below still runs (the D227/D282 screens arbitrate any
            # real command riding beside it).
            record_prediction(norm, msg_id, text)''',
    '''        if cls == "prediction" or (
                cls in ("exit", "trim") and re.search(
                    r"\\b(will|should|expect)\\w*\\b[^.]{0,30}\\d{1,3}\\s*%",
                    text or "", re.I)):
            # D289 (2026-12-11): a claim routed here by the word 'close' in
            # its MARKET sense ("SPX may close around 7075/7080 today", msg
            # 5112) rowed the event but never reached the scoring ledger.
            # D299: the trim+claim mirror — the main route scores exits that
            # carry a claim ('Take 50% ... should make 100%'); this route must
            # too. The claim SCORES; the exit route below still runs.
            record_prediction(norm, msg_id, text)''',
    "claim mirror on exit-precedence")

# C5. close_option pending_close dedupe
sub(JP, '''    if t.get("status") != "open_opt":
        # entry never filled — cancel the resting BUY, book zero, never sell''',
    '''    if t.get("status") == "pending_close":
        # D294-state (2026-12-11): a second exit on an opt row whose close
        # already rests must NOT fall into the never-filled void (it booked
        # PnL 0 and retired the row while the real close LMT still worked —
        # the x523 exit-dedupe hole). A resting close books on its own fill.
        return
    if t.get("status") != "open_opt":
        # entry never filled — cancel the resting BUY, book zero, never sell''',
    "close_option pending_close guard")

# ------------------------------------------------- D. day_close_report
DC = HERE / "day_close_report.py"
sub(DC, '''DAY_START = "2026-11-30 10:00"   # UTC — the NZ-day boundary for this run''',
    '''# D321 (2026-12-11): runtime day boundary — the frozen constant made the
# evening "REALIZED today" aggregate everything since Nov 30. The report runs
# right after the US bell; the day = the US session date (ET), and the ledger
# stamps exit_ts in UTC (ET midnight = 05:00 UTC in EST).
import datetime as _dt  # noqa: E402
_SESSION_DAY = (_dt.datetime.now(_dt.timezone.utc) - _dt.timedelta(hours=5)).date()
DAY_START = f"{_SESSION_DAY} 05:00"''',
    "report: runtime DAY_START")

sub(DC, '''        if str(v.get("expiry") or "")[:10] == "2026-11-30":''',
    '''        if str(v.get("expiry") or "")[:10] == str(_SESSION_DAY):''',
    "report: runtime expiry note")

sub(DC, '''            px = float(v.get("_exit_mark") or v.get("entry"))
            e = float(v.get("entry"))
            q = float(v.get("qty") or 1)
            if v.get("legs"):
                upnl = (e - px) * 100 * q            # credit spread sold''',
    '''            _at_cost = not v.get("_exit_mark")
            px = float(v.get("_exit_mark") or v.get("entry"))
            e = float(v.get("entry"))
            q = float(v.get("qty") or 1)
            if v.get("legs"):
                # D322: sign by the exposure — debit spreads (long) gain when
                # the mark RISES; the credit formula was applied to every row
                upnl = ((px - e) if str(v.get("direction")) == "long"
                        else (e - px)) * 100 * q''',
    "report: legs sign by direction")

sub(DC, '''            L.append(f"  {k} {v.get('instrument')} entry {e} mark {px} "
                     f"-> {upnl:+.2f} exp {v.get('expiry')}")''',
    '''            L.append(f"  {k} {v.get('instrument')} entry {e} mark {px} "
                     f"-> {upnl:+.2f} exp {v.get('expiry')}"
                     + (" (at cost — no mark)" if _at_cost else ""))''',
    "report: at-cost label")

print("WROTE patch_d292 targets")
