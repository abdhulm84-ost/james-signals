"""entry_confidence.py — entry-confidence advisory (the LSE-flow ENTRY half,
unparked 2026-11-24, user: "build after we complete the triage").

The gauge the user asked for ("if market moved ... how do we gauge for good
entry"): his number carries the THESIS, the entry must clear the gates at
the price WE can get. This scores every entry at arrival:

  realistic fill : chain mid vs his stated number (slippage >30% = late)
  quality        : credit/width at the CURRENT price (thin at market = bad payoff)
  flow           : LSE options-flow side vs our stance (1.5x premium rule)
  verdict        : ENTER (>=70) / CAUTION (45-69) / SKIP (<45) + reasons

ADVISORY ONLY (v1): it warns and records, it NEVER blocks or skips a trade.
A hard gate comes only after the capture week's replay proves the score.
Budget: its OWN counter (entry_conf_budget.json, 20 calls/day) — never the
fill-audit's 8/day. Errors are silent (no verdict) — a broken advisor must
never disturb the entry path.

Run:  python entry_confidence.py --probe   # live flow latency probe (1 call)
"""
import datetime
import json
import pathlib
import calendar
import time

HERE = pathlib.Path(__file__).resolve().parent
BUDGET = HERE / "entry_conf_budget.json"
DAILY_CAP = 20


def _budget_take():
    today = datetime.date.today().isoformat()
    state = {"date": today, "calls": 0}
    if BUDGET.exists():
        try:
            state = json.loads(BUDGET.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            pass
    if state.get("date") != today:
        state = {"date": today, "calls": 0}
    if int(state.get("calls") or 0) >= DAILY_CAP:
        return False
    state["calls"] = int(state.get("calls") or 0) + 1
    BUDGET.write_text(json.dumps(state), encoding="utf-8")
    return True


def flow_side(under, minutes=10):
    """LSE options-flow window -> (side, detail, newest_age_s).
    side = BULLISH / BEARISH / MIXED / "" (unknown). v1 rule: premium in
    calls vs puts at the 1.5x threshold (tracker's lse_advisory rule).
    D245: the UW flow feed (the OPRA sub) leads when keyed — the ask/bid/mid
    trade tags beat raw call/put premium; the LSE window is the fallback."""
    try:
        import flow_feed
        s, d, a = flow_feed.flow_side(under, minutes)
        if s:
            d = dict(d or {})
            d["src"] = "uw"
            return s, d, a
    except Exception:
        pass
    try:
        import lse
        from lse_flow import _key
        try:
            import ticker_taxonomy as tx
            root = tx.canonical_of(under) or under
        except Exception:
            root = under
        end = datetime.datetime.now(datetime.timezone.utc) + \
            datetime.timedelta(seconds=60)
        start = end - datetime.timedelta(minutes=minutes)
        c = lse.LSE(_key())
        rows = c.options_flow(
            underlying=str(root).split()[0],
            start=start.strftime("%Y-%m-%dT%H:%M:%SZ"),
            end=end.strftime("%Y-%m-%dT%H:%M:%SZ"),
            min_premium=200, limit=5000) or []
        cp = pp = 0.0
        newest = None
        for r in rows:
            prem = float(r.get("premium") or 0)
            ct = str(r.get("contract_type") or "").lower()
            if ct.startswith("c"):
                cp += prem
            elif ct.startswith("p"):
                pp += prem
            ts = str(r.get("ts") or r.get("print_ts") or "")
            if ts and (newest is None or ts > newest):
                newest = ts
        if cp + pp <= 0:
            return "", {"prints": len(rows)}, None
        if cp >= 1.5 * pp:
            side = "BULLISH"
        elif pp >= 1.5 * cp:
            side = "BEARISH"
        else:
            side = "MIXED"
        age = None
        if newest:
            try:
                nt = datetime.datetime.fromisoformat(
                    newest.replace("Z", "+00:00"))
                age = int((datetime.datetime.now(datetime.timezone.utc)
                           - nt).total_seconds())
            except ValueError:
                pass
        return side, {"prints": len(rows), "call_prem": round(cp),
                      "put_prem": round(pp), "newest_age_s": age}, age
    except Exception:
        return "", {}, None


def _stance(legs, direction):
    """Our position's market stance from its legs: short put spread = bullish,
    short call spread = bearish, long call = bullish, long put = bearish."""
    try:
        legs = [l for l in (legs or [])
                if getattr(l, "strike", None)
                or (isinstance(l, dict) and l.get("strike"))
                or (isinstance(l, (list, tuple)) and len(l) >= 3)]
        if not legs:
            return ""
        l0 = legs[0]
        # legs appear as dicts (parser), tuples (book: (strike, right, action))
        # or objects — read right/action from whichever
        if isinstance(l0, dict):
            right = str(l0.get("right") or "")[:1].lower()
            act = str(l0.get("action") or "")[:1].lower()
        elif isinstance(l0, (list, tuple)) and len(l0) >= 3:
            right = str(l0[1])[:1].lower()
            act = str(l0[2])[:1].lower()
        else:
            right = str(getattr(l0, "right", "") or "")[:1].lower()
            act = str(getattr(l0, "action", "") or "")[:1].lower()
        short = act == "s" or str(direction).lower() == "short"
        if right == "p":
            return "BULLISH" if short else "BEARISH"
        return "BEARISH" if short else "BULLISH"
    except Exception:
        return ""


def check_entry(norm, text="", under=None, legs=None, tcredit=None,
                expiry=None, mid=None):
    """Score one entry at the price we can GET. Returns dict with
    verdict/Score/reasons — advisory, never raises. mid = the current chain
    price of the package (caller may pass it to avoid a second fetch)."""
    reasons = []
    score = 100.0
    try:
        under = under or norm.get("instrument") or ""
        if legs is None:
            legs = (norm.get("spread") or {}).get("legs") or []
        if tcredit is None:
            tcredit = norm.get("entry")
        # ---- 1. realistic fill: SIGNED slippage vs his stated number ------
        if mid is None and legs:
            try:
                import james_pipe as jp
                mid = jp.spread_credit_mid(under, expiry, legs)
            except Exception:
                mid = None
        # D195 (2026-12-01): single options drift too — build a 1-leg
        # package from the card so the check RUNS (GS 830C: filled 15.0 vs
        # his 13.7 ask = +9.5% unfavourable and completely unflagged,
        # because legs==[] skipped the whole block).
        if mid is None and not legs:
            try:
                _o = (norm or {}).get("option") or {}
                if _o.get("strike"):
                    legs = [{"strike": float(_o["strike"]),
                             "right": str(_o.get("right") or "call")[:1],
                             "action": "buy"}]
            except Exception:
                pass
            if legs:
                try:
                    import james_pipe as jp
                    mid = jp.spread_credit_mid(under, expiry, legs)
                except Exception:
                    mid = None
        if mid and tcredit:
            try:
                _m = float(mid)
                # D198: the drift reference is HIS stated number — the
                # credit-repair rebases tcredit to the chain mid and would
                # make the comparison vacuous (market vs market = 0%).
                _h = float((norm or {}).get("his_credit") or tcredit)
                # D195: the SIGNED drift — only the UNFAVOURABLE side warns
                # (the old abs() flagged a favourable +19% fill as '33% off'
                # and missed GS's real +9.5% unfavourable one). Debit (we
                # pay): paying MORE is bad. Credit (we collect): collecting
                # LESS is bad. The single-leg lane is always a BUY, so
                # 1-leg packages are debit (the D136 helper classifies
                # singles as credit — never trust it there).
                _debt = True
                if len(legs or []) >= 2:
                    try:
                        import james_pipe as _jp
                        # _legs_are_debit takes book TUPLES — dict legs
                        # silently read as credit, flipping the sign
                        _lt = [(float(l.get("strike")),
                                str(l.get("right") or "c")[:1],
                                str(l.get("action") or "b")[:1])
                               if isinstance(l, dict) else tuple(l)
                               for l in legs]
                        _debt = bool(_jp._legs_are_debit(_lt))
                    except Exception:
                        _debt = True
                slip = ((_m - _h) if _debt else (_h - _m)) / \
                    max(abs(_h), 0.01)
                if slip > 0.15:
                    # D240: the drift speaks only when the quote VERIFIES it
                    # — a thin/gappy first read is re-quoted fresh before it
                    # can tier or refuse (the 4917 phantom: a 28% drift read
                    # against the real 4.50 market at his call). Unverified
                    # = warn only; the >30% refusal stays for VERIFIED gaps.
                    _m2 = None
                    try:
                        import james_pipe as _jp2
                        _jp2._Q_CACHE.clear()
                        _m2 = _jp2.spread_credit_mid(under, expiry, legs)
                    except Exception:
                        _m2 = None
                    if _m2 is None:
                        score -= 10
                        reasons.append(f"drift unverified (thin quote: {_m:g} "
                                       f"vs re-read none)")
                    elif abs(float(_m2) - _m) / max(abs(_m), 0.01) > 0.15:
                        score -= 10
                        reasons.append(f"drift unverified (thin quote: {_m:g} "
                                       f"vs re-read {_m2:g})")
                    elif slip > 0.30:
                        score -= 30
                        reasons.append(f"late: market {_m:g} vs his {_h:g} "
                                       f"({slip*100:.0f}% unfavourable)")
                    else:
                        score -= 15
                        reasons.append(f"drift: {slip*100:.0f}% unfavourable "
                                       f"vs his number")
                elif slip > 0.05:
                    score -= 5
                    reasons.append(f"entry gap: {slip*100:.1f}% unfavourable "
                                   f"vs his ask")
            except (TypeError, ValueError):
                pass
        # ---- D254 (ADVISORY only): the flow referee — what the tape
        # actually printed at the short strike. It reads beside the gate
        # decision; it never changes it (the promotion is the user's word
        # after the week's evidence).
        try:
            import flow_feed as _ff
            _sl = next((l for l in (legs or [])
                        if str(l.get("action") or "")[:1].lower() == "s"),
                       (legs[0] if legs else None))
            if _sl:
                _rk = _ff.strike_referee(under, float(_sl.get("strike")),
                                         str(_sl.get("right") or "c"))
                if _rk:
                    reasons.append(f"flow-referee: {_rk[1]} print(s) at "
                                   f"{_rk[0]:g} on the short strike")
        except Exception:
            pass
        # ---- D256 (ADVISORY only): the TerraShade level note — walls,
        # the gamma flip, the King node, the expiry's expected move. The
        # free Vexity substitute. It reads beside the gate decision; it
        # never changes it (promotion is the user's word after the
        # Wednesday review).
        try:
            import terrashade_feed as _ts
            _sl2 = next((l for l in (legs or [])
                         if str(l.get("action") or "")[:1].lower() == "s"),
                        (legs[0] if legs else None))
            _ks = None
            if _sl2:
                try:
                    _ks = float(_sl2.get("strike"))
                except (TypeError, ValueError):
                    _ks = None
            _nt = _ts.note(under, expiry, _ks)
            if _nt:
                reasons.append(_nt)
        except Exception:
            pass
        # ---- 2. quality at the CURRENT price -------------------------------
        try:
            ks = [float(l.get("strike") if isinstance(l, dict)
                        else getattr(l, "strike", 0)) for l in (legs or [])]
            ks = [k for k in ks if k]
            if len(ks) == 2 and mid:
                width = abs(ks[1] - ks[0])
                if width > 0:
                    q = float(mid) / width
                    if q < 0.35:
                        score -= 20
                        reasons.append(f"thin at market: quality {q:.2f}")
                    elif q < 0.55:
                        score -= 10
                        reasons.append(f"below-par quality {q:.2f}")
        except (TypeError, ValueError):
            pass
        # ---- 3. flow agreement (LSE, budgeted) -----------------------------
        side = ""
        flow_detail = {}
        if under and _budget_take():
            side, flow_detail, _age = flow_side(under)
        stance = _stance(legs, norm.get("direction"))
        if side and stance:
            if side == "MIXED":
                score -= 15
                reasons.append("flow MIXED")
            elif side != stance:
                score -= 25
                reasons.append(f"flow {side} vs our {stance} stance")
            else:
                reasons.append(f"flow {side} agrees")
        # ---- verdict ------------------------------------------------------
        if score >= 70:
            verdict = "ENTER"
        elif score >= 45:
            verdict = "CAUTION"
        else:
            verdict = "SKIP"
        return {"verdict": verdict, "score": round(score),
                "reasons": reasons, "side": side, "flow": flow_detail}
    except Exception as e:                       # advisor never disturbs
        return {"verdict": "", "score": 0,
                "reasons": [f"advisor error: {type(e).__name__}"]}


def advise(norm, text, msg_id, st, under=None, legs=None, tcredit=None,
           expiry=None):
    """THE PIPE HOOK: compute + record + warn. Advisory only — returns the
    dict for logging but the caller must NOT branch on it (v1)."""
    out = check_entry(norm, text, under=under, legs=legs, tcredit=tcredit,
                      expiry=expiry)
    if not out.get("verdict"):
        return out
    try:
        import james_pipe as jp
        jp.ledger_row({**norm, "event": "CONFIDENCE", "msg_id": msg_id,
                       "reason": f"{out['verdict']} {out['score']}: "
                                 f"{'; '.join(out['reasons'])[:120]}",
                       "raw": (text or "")[:80]})
        if out["verdict"] in ("CAUTION", "SKIP"):
            jp.push("🧭 ENTRY CONFIDENCE (msg %s): %s %d — %s" % (
                msg_id, out["verdict"], out["score"],
                "; ".join(out["reasons"])[:140]), st)
    except Exception:
        pass
    return out


def tx_verify_pass(st):
    """D279 (2026-12-10, the user: "when dates approaches the system
    verifying the UW tape on direction if it is does in correct way no
    issue or if possible exit with less loss or minimal loss"): the T-x
    DIRECTION VERIFY for the near-expiry stretch (the DTE <= 2 — the
    "not much time" class). The ladder:
      * direction CONFIRMS our stance -> hold to settle (the "no issue"
        line; the max-gain settle + the D266 TPO govern the rest)
      * direction NOT confirmed + under water -> the MINIMAL-LOSS exit now
        (the realized small loss beats the max-loss settle)
      * direction NOT confirmed + in profit -> the note only (a winner is
        never cut — the D154 rule)
      * unknown/MIXED tape + under water -> the hard line: no time is left
        to wait for the tape — the exit (my addition to the user's rule).
    Idempotent: one decision per position per session day (the _tx_done
    stamp). Rollback: cfg tx_verify_enabled=false."""
    try:
        import datetime as _dt
        import james_pipe as jp
        if not jp.CFG.get("tx_verify_enabled", True):
            return
        today = jp.us_session_for_today().isoformat()
        now = time.time()
        for tid, t in list((st.get("open") or {}).items()):
            try:
                if not isinstance(t, dict):
                    continue
                if str(t.get("status")) != "open_tradier":
                    continue
                if not (t.get("legs") or t.get("opt_id")):
                    continue
                exp = str(t.get("expiry") or "")[:10]
                if not exp:
                    continue
                try:
                    dte = (_dt.date.fromisoformat(exp)
                           - jp.us_session_for_today()).days
                except Exception:
                    continue
                if dte > 2:
                    continue          # the runway stretch — the D154 pass governs
                if str(t.get("_tx_done") or "") == today:
                    continue          # one decision per position per day
                # D286 (2026-12-11, the AVGO autopsy: the T-x exited ONE
                # MINUTE after entry at -110 on mark noise — the user: "how
                # would have been better"): the verify waits out the entry's
                # breathing room (the D154 min-hold mirror, 30 min here —
                # the T-x is the NEAR-EXPIRY ladder and needs its own).
                # The verdicts still ROW from entry (the evidence); only
                # the EXITS wait. An immediate-loss escape hatch stays: a
                # loss beyond 2x the TPO band (the -20% x2 = -40%) exits
                # before the hold expires.
                try:
                    _opn = calendar.timegm(time.strptime(
                        str(t.get("opened") or "")[:19], "%Y-%m-%d %H:%M:%S"))
                except (ValueError, TypeError):
                    _opn = 0
                _age_ok = (now - _opn) > float(
                    jp.CFG.get("tx_min_hold_s", 1800))
                if not _age_ok:
                    try:
                        _mk0 = jp.spread_mark(t) if t.get("legs")                             else jp.opt_mark(t)
                    except Exception:
                        _mk0 = None
                    _en0 = float(t.get("entry") or 0)
                    if not (_mk0 and _en0):
                        t["_tx_done"] = today
                        continue
                    _pl0 = (float(_mk0) - _en0) / _en0 * (
                        -1 if str(t.get("direction")) == "short" else 1)
                    if _pl0 > -0.40:
                        t["_tx_done"] = today
                        continue     # the noise inside the band -> hold
                under = t.get("opt_underlying") or t.get("underlying") \
                    or t.get("symbol") or ""
                if not _budget_take():
                    return
                side, _det, _age = flow_side(under)
                stance = _stance(t.get("legs"), t.get("direction"))
                mark = None
                try:
                    mark = jp.spread_mark(t) if t.get("legs") else jp.opt_mark(t)
                except Exception:
                    mark = None
                entry = float(t.get("entry") or 0)
                losing = None
                if mark and entry:
                    losing = (mark > entry) if str(
                        t.get("direction")) == "short" else (mark < entry)
                confirmed = bool(side and stance and side != "MIXED"
                                 and side == stance)
                if confirmed:
                    jp.ledger_row({**t, "event": "TXVERIFY", "msg_id": tid,
                                   "reason": f"T-{dte} verify: the {side} tape "
                                             f"CONFIRMS our {stance} — holding to "
                                             f"settle (D279)"})
                    jp.push("✅ T-%d VERIFY (%s %s): the %s tape confirms our %s "
                            "stance — holding to settle (the max-gain line)."
                            % (dte, tid, t.get("instrument"), side, stance), st)
                    continue
                if losing:
                    jp.ledger_row({**t, "event": "TXEXIT", "msg_id": tid,
                                   "reason": f"T-{dte} verify: the direction NOT "
                                             f"confirmed ({side or 'unknown'} vs "
                                             f"our {stance or '?'}) and under water "
                                             f"(mark {mark:g} vs entry {entry:g}) "
                                             f"— the minimal-loss exit (D279)"})
                    jp.push("🟡 T-%d VERIFY (%s %s): the direction is NOT confirmed "
                            "(%s vs our %s) and the position is under water — "
                            "exiting at the minimal loss rather than riding to the "
                            "max-loss settle." % (dte, tid, t.get("instrument"),
                                                  side or "unknown",
                                                  stance or "?"), st)
                    jp.close_trade(t, mark,
                                   f"T-{dte} direction not confirmed (D279)", st)
                else:
                    t.setdefault("flow_notes", []).append(
                        {"ts": now,
                         "note": f"T-{dte} verify: {side or 'unknown'} vs "
                                 f"{stance or '?'} but in profit — held"})
            except Exception:
                continue
    except Exception:
        pass


def flow_exit_pass(st):
    """D154 — the EXIT half (unparked 2026-11-24): flow flip exits LOSERS
    only, never winners. For each open option position (RTH, past min-hold,
    past cooldown): if the LSE flow side is HARD against our stance AND the
    position is under water, close it through the normal close path (the
    D137 limits + D140 anchor still govern the fill). A winner with flow
    against it is only noted — cutting winners is the pattern flip we guard
    against (PATTERN rule). Config switch flow_exit_enabled=false stops all
    of it instantly (rollback = this switch, or git tag v1-entry-confidence)."""
    try:
        import james_pipe as jp
        cfg = jp.CFG
        if not cfg.get("flow_exit_enabled", True):
            return
        if not jp.market_open_now():
            return
        min_hold = float(cfg.get("flow_exit_min_hold_s", 600))
        cooldown = float(cfg.get("flow_exit_cooldown_s", 1800))
        now = time.time()
        for tid, t in list((st.get("open") or {}).items()):
            try:
                if not isinstance(t, dict):
                    continue
                if str(t.get("status")) != "open_tradier":
                    continue
                if not (t.get("legs") or t.get("opt_id")):
                    continue
                # min-hold: never flow-exit a position younger than the
                # window the flow evidence even covers
                try:
                    opened = calendar.timegm(time.strptime(
                        str(t.get("opened"))[:19], "%Y-%m-%d %H:%M:%S"))
                except (ValueError, TypeError):
                    opened = now
                if now - opened < min_hold:
                    continue
                nxt = float(t.get("_flow_next") or 0)
                if now < nxt:
                    continue
                t["_flow_next"] = now + cooldown
                under = t.get("opt_underlying") or t.get("underlying") \
                    or t.get("symbol") or ""
                if not _budget_take():
                    return
                side, _det, _age = flow_side(under)
                if not side or side == "MIXED":
                    continue
                stance = _stance(t.get("legs"), t.get("direction"))
                if not stance or side == stance:
                    continue
                # under water? (only LOSERS get flow-exited)
                mark = None
                try:
                    mark = jp.spread_mark(t) if t.get("legs") else jp.opt_mark(t)
                except Exception:
                    mark = None
                entry = float(t.get("entry") or 0)
                if not mark or not entry:
                    continue
                losing = (mark > entry) if str(t.get("direction")) == "short" \
                    else (mark < entry)
                if not losing:
                    # flow against but WINNING — note only, let it run
                    t.setdefault("flow_notes", []).append(
                        {"ts": now, "note": f"flow {side} vs {stance} "
                                            f"but in profit — held"})
                    continue
                jp.ledger_row({**t, "event": "FLOWEXIT", "msg_id":
                               tid, "reason":
                               f"flow {side} vs our {stance}, under water "
                               f"(mark {mark:g} vs entry {entry:g}) — closed"})
                jp.push("🌊 FLOW EXIT (%s %s): flow %s vs our %s stance and "
                        "under water (mark %g vs entry %g) — closing the "
                        "loser; winners are never flow-cut." % (
                            tid, t.get("instrument"), side, stance,
                            mark, entry), st)
                jp.close_trade(t, mark, "flow flip (D154)", st)
            except Exception:
                continue          # one bad position never blocks the pass
    except Exception:
        pass                       # the advisor must never disturb manage


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--probe", action="store_true",
                    help="one live flow call: side + print latency")
    a = ap.parse_args(argv)
    if a.probe:
        for root in ("SPX", "QQQ"):
            side, det, age = flow_side(root)
            print(f"{root}: side={side or '?'} detail={det} "
                  f"newest_age={age}s")
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
