# -*- coding: utf-8 -*-
"""patch_d291b.py — the PIPE battery (2026-12-11 full-stack scan, P0).

james_pipe.py fixes:
- D291 (live storm): the expired gate is now terminal for PAST-DTE contracts
  at ANY clock (the 12/08 stubs re-closed every cycle during US hours).
- D311: the settle never strands on an unknown broker view for past-DTE rows.
- D310: the debit-structure settle sign (parse_credit is unsigned).
- D291/TPO lifecycle: a filled TPO BOOKS; any exit cancels the resting TPO;
  refusals/exceptions count toward the re-place cap (D302).
- D292: close_qty survives placement so trims book as trims.
- D293/D317: every "FILL in status" gate becomes an EXACT match (partials
  never book as complete) — 12 sites.
- D297/D316: cancel-fail never voids a live order (D130 re-verify).
- D295: the D155 zombie-revive keeps the id until the cancel is confirmed.
- D290: the entry reader books the NET of leg fills (package premium), flags
  PARTIAL packages as BROKEN STRUCTURE (rebuild on filled legs + close), and
  runs the D294 fill-time gate (net < 25% of the called credit = dead vehicle
  -> flatten; adopted under the user's fix mandate 2026-12-11).
- D301: save_state goes atomic (tmp+replace) — the hottest write.
- D296 (state audit): signals.csv trade_id joins.
- D311: _positions_now reads the venue that HOLDS the book (Alpaca), not the
  Tradier sandbox.
"""
import ast
import pathlib

P = pathlib.Path(__file__).parent / "james_pipe.py"
src = P.read_text(encoding="utf-8")
orig = src


def sub(anchor, repl, label, all=False):
    global src
    n = src.count(anchor)
    if not all:
        assert n == 1, f"{label}: anchor count {n} != 1"
    else:
        assert n >= 1, f"{label}: anchor not found"
    src = src.replace(anchor, repl) if all else src.replace(anchor, repl, 1)
    print(f"OK  {label} ({n} site(s))")


# ------------------------------------------------- 1. save_state atomic
sub('''def save_state(st):
    STATE.write_text(json.dumps(st, indent=1), encoding="utf-8")''',
    '''def save_state(st):
    # D301 (2026-12-11): atomic write — the hottest write in the system was a
    # bare write_text; a crash mid-write truncates state (the ledger-truncation
    # incident class). tmp + os.replace everywhere.
    _tmp = STATE.with_suffix(".json.tmp")
    _tmp.write_text(json.dumps(st, indent=1), encoding="utf-8")
    _tmp.replace(STATE)''',
    "save_state atomic")

# ------------------------------------------------- 2. ledger trade_id
sub('''    row = dict(row)
    row.setdefault("ts", now())''',
    '''    row = dict(row)
    row.setdefault("ts", now())
    # D296 (2026-12-11): the join key — callers pass {**t} which carries id,
    # never trade_id; 8,869 of 9,026 rows lost their trade join.
    row.setdefault("trade_id", row.get("id"))''',
    "ledger trade_id")

# ------------------------------------------------- 3. helpers
sub('''def _tradier_close_status(oid):''',
    '''def _st_is_filled(s):
    """D293 (2026-12-11): 'FILL' in status matches PARTIALLY_FILLED — every
    booking gate must match the EXACT terminal state."""
    return str(s or "").strip().lower() == "filled"


def _st_is_partial(s):
    return str(s or "").strip().lower() == "partially_filled"


def _tradier_close_status(oid):''',
    "status helpers")

# ------------------------------------------------- 4. expired any-clock gate
sub('''        _exp = str(t.get("expiry") or "")
        if (_exp and _exp <= us_today().isoformat()
                and not market_open_now()):''',
    '''        _exp = str(t.get("expiry") or "")
        # D291 (2026-12-11 full-stack scan): a PAST-DTE contract is dead at ANY
        # clock — the post-bell-only gate let the 12/08 stubs re-place closes
        # every cycle during US hours forever (the live storm). Same-day
        # expiries keep the post-bell rule (the day's closes come first).
        if (_exp and (_exp < us_today().isoformat()
                      or (_exp <= us_today().isoformat()
                          and not market_open_now()))):''',
    "expired any-clock gate")

# ------------------------------------------------- 5. settle: no strand + sign
sub('''        _dead = bool(t.get("_close_dead")) or (_same_day and _session_closed_now())
        if not _dead and (_pos_unknown or
                          any(_occ_key(t, l) in pos for l in legs)):
            continue                       # still at the broker: keep closing''',
    '''        _dead = bool(t.get("_close_dead")) or (_same_day and _session_closed_now())
        _past = exp < _today
        # D311 (2026-12-11): held legs always keep closing, but a PAST-DTE row
        # must NEVER strand on an unknown broker view (the _pos_unknown wait
        # held TL4973/4991/5005/5011 for three days). Live rows keep the guard.
        if any(_occ_key(t, l) in pos for l in legs):
            continue                       # still at the broker: keep closing
        if not (_dead or _past) and _pos_unknown:
            continue                       # live row + broker view down: wait''',
    "settle no-strand")

sub('''            if legs:
                pnl = _spread_expiry_pnl(legs, t.get("entry"), t.get("qty") or 0, S)''',
    '''            if legs:
                _e = t.get("entry")
                # D310 (2026-12-11): the debit sign — parse_credit returns a
                # positive magnitude and this path passed it raw, flipping
                # every debit-structure settle (the D136 fix landed in the
                # park/shadow paths, never here).
                try:
                    _e = (-abs(float(_e)) if _legs_are_debit(legs)
                          else abs(float(_e))) if _e is not None else None
                except (TypeError, ValueError):
                    _e = t.get("entry")
                pnl = _spread_expiry_pnl(legs, _e, t.get("qty") or 0, S)''',
    "settle debit sign")

# ------------------------------------------------- 6. TPO lifecycle
sub('''                t["_tpo"] = False
                t["_tpo_replaces"] = int(t.get("_tpo_replaces") or 0) + 1
            else:
                return
        else:
            return''',
    '''                t["_tpo"] = False
                t["_tpo_replaces"] = int(t.get("_tpo_replaces") or 0) + 1
            else:
                return
        elif _ost == "filled" and _opx is not None:
            # D291 (2026-12-11): a FILLED take-profit BOOKS. The old else
            # swallowed it — the book stayed open and the next stop/his-exit
            # double-closed a flat position (or the TPO reversed the account).
            log(f"D291 TPO {t.get('id')}: filled at {_opx} — banking")
            t["close_reason"] = (t.get("close_reason")
                                 or "TPO +20% filled (D266)")
            book_tradier_close(t, float(_opx), st)
            return
        else:
            return''',
    "TPO fill books")

sub('''    t["exit_price"], t["exit_ts"] = fill_px, now()
    t.pop("close_order_id", None)''',
    '''    t["exit_price"], t["exit_ts"] = fill_px, now()
    t.pop("close_order_id", None)
    # D291 (2026-12-11): any exit booking cancels the resting TPO — a live
    # take-profit over a closed position re-opens the account (the double-
    # close class). The TPO's own fill books through here too (idempotent).
    if t.get("tpo_id"):
        try:
            _venue_exec(t).cancel(t.get("tpo_id"))
        except Exception:
            pass
        t.pop("tpo_id", None)
        t["_tpo"] = False''',
    "TPO cancelled on booking")

sub('''    legs = t.get("legs") or []
    px = round(entry * (0.8 if legs else 1.2), 2)''',
    '''    legs = t.get("legs") or []
    # D308 (2026-12-11): the factor follows the EXPOSURE, not legs-presence —
    # short exposure buys back at 0.8x (the price must FALL 20%); long exposure
    # sells at 1.2x. The old legs test sent short singles a marketable 1.2x
    # buy-back (instant fill at a flat/loss instead of the +20% book).
    _shortish = str(t.get("direction") or "").lower() != "long"
    if legs:
        _shortish = not _legs_are_debit(legs)
    px = round(entry * (0.8 if _shortish else 1.2), 2)''',
    "TPO factor by exposure")

sub('''    except Exception as e:
        log(f"D266 TPO place failed {t.get('id')}: {e}")
        t["_tpo_retry_at"] = time.time() + 1800      # D288
        return''',
    '''    except Exception as e:
        log(f"D266 TPO place failed {t.get('id')}: {e}")
        t["_tpo_replaces"] = int(t.get("_tpo_replaces") or 0) + 1   # D302
        if int(t.get("_tpo_replaces") or 0) >= 3:
            t["_tpo_retired"] = True
        t["_tpo_retry_at"] = time.time() + 1800      # D288
        return''',
    "TPO exception counts to cap")

sub('''        if _close_refusal_dead(_why):
            t["_close_dead"] = True
        t["_tpo_retry_at"] = time.time() + 1800
        return''',
    '''        if _close_refusal_dead(_why):
            t["_close_dead"] = True
        t["_tpo_replaces"] = int(t.get("_tpo_replaces") or 0) + 1   # D302
        if int(t.get("_tpo_replaces") or 0) >= 3:
            t["_tpo_retired"] = True
        t["_tpo_retry_at"] = time.time() + 1800
        return''',
    "TPO refusal counts to cap")

# ------------------------------------------------- 7. close_qty survives
sub('''        _cq = t.pop("close_qty", None) or t.get("qty") or 1''',
    '''        # D292 (2026-12-11): close_qty STAYS on the row — book_tradier_close
        # pops it at booking. Popping here made every trim book as a FULL
        # close (the remainder rode unmanaged at the broker).
        _cq = t.get("close_qty") or t.get("qty") or 1''',
    "close_qty survives")

# ------------------------------------------------- 8. exact status gates
sub('    if "FILLED" in s and fill is not None:',
    '    if _st_is_filled(s) and fill is not None:',
    "exact gate check_tradier_close")
sub('    if fill and status and "FILLED" in status:',
    '    if fill and _st_is_filled(status):',
    "exact gate book_option_close")
sub('            if "FILL" in st_u:',
    '            if _st_is_filled(st_u):', "exact gate st_u", all=True)
sub('        if "FILL" in su:',
    '        if _st_is_filled(su):', "exact gate su", all=True)
sub('        if "FILLED" in status or "EXECUTED" in status:',
    '        if str(status or "").strip().lower() in ("filled", "executed"):',
    "exact gate executed vocab")
sub('        if st_after and "FILL" in str(st_after).upper() and fill_after:',
    '        if st_after and _st_is_filled(st_after) and fill_after:',
    "exact gate D173 re-verify")
sub('                if _sa and "FILL" in str(_sa).upper() and _fa:',
    '                if _sa and _st_is_filled(_sa) and _fa:',
    "exact gate 9832")
sub('                    still_filled = "FILL" in (st_after or "").upper()',
    '                    still_filled = _st_is_filled(st_after)',
    "exact gate 10157")
sub('            if _st_c and "FILL" in _st_c.upper():',
    '            if _st_is_filled(_st_c):', "exact gate D137 A")
sub('            if _st2 and "FILL" in _st2.upper():',
    '            if _st_is_filled(_st2):', "exact gate D137 B")
sub('        if fill and st_close and "FILLED" in st_close:',
    '        if fill and _st_is_filled(st_close):', "exact gate 10322")

# ------------------------------------------------- 9. cancel-fail never voids
sub('''                except Exception as e:
                    ok_c, why_c = False, str(e)
                t["status"], t["pnl"] = "closed", 0.0''',
    '''                except Exception as e:
                    ok_c, why_c = False, str(e)
                # D297 (2026-12-11): a FAILED cancel is not a void — the order
                # can still fill later with the book flat (the orphan class).
                # Book zero only on a confirmed cancel; else back off (D130).
                if not ok_c:
                    t["_close_retry_at"] = time.time() + 1800
                    log(f"D297 stale cancel failed {t['id']}: {why_c} — "
                        f"stays pending, will re-verify")
                    continue
                t["status"], t["pnl"] = "closed", 0.0''',
    "cancel-fail site A")

sub('''                            except Exception as e:
                                log(f"opt stale cancel failed {t['order_id']}: {e}")
                    t["status"], t["pnl"] = "closed", 0.0''',
    '''                            except Exception as e:
                                log(f"opt stale cancel failed {t['order_id']}: {e}")
                    # D297 (2026-12-11): re-verify before the void (D130) — a
                    # cancel that failed because the order FILLED must not
                    # book "no position" over a live trade.
                    try:
                        _vf, _vp = _tradier_close_status(t.get("order_id"))
                    except Exception:
                        _vf, _vp = None, None
                    if _st_is_filled(_vf):
                        log(f"D297 {t['id']}: stale cancel raced a FILL — "
                            f"left to the reconcile, not voided")
                        continue
                    t["status"], t["pnl"] = "closed", 0.0''',
    "cancel-fail site B")

# ------------------------------------------------- 10. D155 zombie: D173
sub('''        if _age > 1800:
            try:
                _TRADIER().cancel(t.get("close_order_id"))
            except Exception:
                pass                    # cancel best-effort; revert regardless
            t.pop("close_order_id", None)''',
    '''        if _age > 1800:
            try:
                _ok_z, _why_z = _venue_exec(t).cancel(t.get("close_order_id"))
            except Exception as e:
                _ok_z, _why_z = False, str(e)
            # D295 (2026-12-11): never pop the id without a terminal
            # confirmation (D173) — a failed cancel leaves the old close LMT
            # resting and the re-fire stacks a duplicate (the x523 class).
            if not _ok_z:
                t["lim_at"] = time.time()
                log(f"D295 zombie cancel failed {t['id']}: {_why_z} — id kept")
                return
            t.pop("close_order_id", None)''',
    "D155 zombie D173")

# ------------------------------------------------- 11. _positions_now venue
sub('''def _positions_now():
    """{occ: qty} from the broker; {} on any failure."""
    try:
        import urllib.request as _u
        from james_exec import TradierConfig
        cfg = TradierConfig.load("sandbox")''',
    '''def _positions_now():
    """{occ: qty} from the broker that HOLDS the book. D311 (2026-12-11): the
    old read hit the Tradier SANDBOX while the book trades Alpaca — wrong-
    account truth (the drift guard judged the wrong account) and stranded
    settles. {} on empty, None on failure."""
    if str(CFG.get("option_venue") or "").lower() == "alpaca":
        try:
            import alpaca_exec
            ex = alpaca_exec.AlpacaOptionsExecutor()
            r = ex._call("GET", "/positions")
            out = {}
            for p in ((r.get("data") or [])
                      if isinstance(r.get("data"), list) else []):
                out[str(p.get("symbol") or "").upper().replace(" ", "")] = int(
                    float(p.get("qty") or 0))
            return out
        except Exception:
            return None
    try:
        import urllib.request as _u
        from james_exec import TradierConfig
        cfg = TradierConfig.load("sandbox")''',
    "_positions_now venue")

# ------------------------------------------------- 12. _close_status delegate
sub('''    if str((t or {}).get("venue") or "").lower() == "alpaca":
        try:
            import alpaca_exec
            ex = alpaca_exec.AlpacaOptionsExecutor()
            r = ex._call("GET", f"/orders/{oid}")
            d = (r.get("data") or {})
            _s = str(d.get("status") or "")
            _f = d.get("filled_avg_price")
            return _s, (float(_f) if _f not in (None, "") else None)
        except Exception:
            return None, None
    return _tradier_close_status(oid)''',
    '''    if str((t or {}).get("venue") or "").lower() == "alpaca":
        try:
            import alpaca_exec
            ex = alpaca_exec.AlpacaOptionsExecutor()
            # D291: delegate to order_fill — it fans out composite ids and
            # aggregates package fills (the raw GET 404'd on id1,id2).
            return ex.order_fill(oid)
        except Exception:
            return None, None
    return _tradier_close_status(oid)''',
    "_close_status delegate")

# ------------------------------------------------- 13. reader netting + gate
sub('''        for _o in str(oid).split(","):
            _o = _o.strip()
            if not _o:
                continue
            try:
                st_o, fill = _tradier_close_status(_o)
            except Exception:
                st_o, fill = None, None
            if "FILL" in str(st_o or "").upper() and fill:
                _sig = t.get("entry")
                try:
                    rebase_levels(t, fill)
                except Exception:
                    pass
                t["status"] = "open_tradier"
                t["fill_note"] = (f"fill reconciled at the exit door "
                                  f"(D264) @ {fill}")
                try:
                    _warn_entry_fill(t, fill, _sig, st)
                except Exception:
                    pass
                ledger_row({**t, "event": "ORDER", "reason": t["fill_note"]})
                log(f"D264 reconcile {t.get('id')}: filled @ {fill} "
                    f"(the exit door made it visible)")
                _place_tpo(t, st)
                break''',
    '''        # D290 (2026-12-11): the PACKAGE reader — the entry is the NET of the
        # leg fills (sells minus buys), never one leg's price (the wing's 1.35
        # booked -865 against a real -495; the D139 alert fired on the
        # artifact). 'filled' now comes from the aggregate (every leg filled).
        try:
            st_o, fill = _tradier_close_status(oid)
        except Exception:
            st_o, fill = None, None
        if _st_is_partial(st_o):
            # D290: a partially-filled package is a BROKEN structure — the
            # filled legs are live exposure. Rebuild the row on the FILLED
            # legs and close those (never the intended package).
            _lf = None
            try:
                _lf = _venue_exec(t).leg_fills(oid)
            except Exception:
                _lf = None
            _kept = []
            for (_sym, _side, _fq, _px, _s2) in (_lf or []):
                if _fq and str(_s2) == "filled":
                    _m = re.match(r"[A-Z]+\\d{6}([CP])(\\d{8})", str(_sym))
                    if _m:
                        _kept.append([int(_m.group(2)) / 1000,
                                      "call" if _m.group(1) == "C" else "put",
                                      "buy" if str(_side) == "buy" else "sell"])
            t["fill_note"] = (t.get("fill_note") or "") + (
                " | D290 BROKEN STRUCTURE — partial package")
            ledger_row({**t, "event": "ALERT", "reason": t["fill_note"]})
            push(f"\\U0001f6a8 BROKEN STRUCTURE {t.get('id')} — partial "
                 f"package; the filled legs are live exposure", st)
            if _kept:
                t["legs"] = _kept
                t["status"] = "open_tradier"
                try:
                    close_trade(t, float(fill or 0), "D290 broken structure", st)
                except Exception:
                    pass
            continue
        if _st_is_filled(st_o) and fill:
            _called = None
            try:
                _called = abs(float(t.get("entry") or 0))
            except (TypeError, ValueError):
                _called = None
            _sig = t.get("entry")
            _net = abs(float(fill))
            try:
                rebase_levels(t, _net)
            except Exception:
                pass
            t["status"] = "open_tradier"
            t["fill_note"] = (f"fill reconciled at the exit door "
                              f"(D264) @ {_net:g} net")
            try:
                _warn_entry_fill(t, _net, _sig, st)
            except Exception:
                pass
            ledger_row({**t, "event": "ORDER", "reason": t["fill_note"]})
            log(f"D264 reconcile {t.get('id')}: filled @ {_net:g} net "
                f"(the exit door made it visible)")
            if _called and _net < 0.25 * _called:
                # D294 fill-time gate (adopted 2026-12-11 under the user's fix
                # mandate): a fill netting <25% of the called credit is a dead
                # vehicle — flatten at once (the TL5115 1.35-vs-8.00 class).
                # Downside: a volatile fill that recovers gets cut small; the
                # cut is bounded to the filled package. Say the word to remove.
                t["fill_note"] += (f" | D294 fill-time gate: net {_net:g} < 25% "
                                   f"of called {_called:g} — flattening")
                ledger_row({**t, "event": "ALERT", "reason": t["fill_note"]})
                push(f"\\U0001f6a8 FILL-TIME GATE {t.get('id')} — net "
                     f"{_net:g} vs called {_called:g}; flattening the dead "
                     f"vehicle", st)
                try:
                    close_trade(t, _net, "D294 fill-time gate", st)
                except Exception:
                    pass
                continue
            _place_tpo(t, st)
            continue''',
    "reader netting + fill-time gate")

ast.parse(src)
P.write_text(src, encoding="utf-8")
print(f"\\nWROTE {P}  ({len(src) - len(orig):+d} chars)")
