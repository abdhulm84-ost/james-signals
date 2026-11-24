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
    calls vs puts at the 1.5x threshold (tracker's lse_advisory rule)."""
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
        legs = [l for l in (legs or []) if getattr(l, "strike", None)
                or (isinstance(l, dict) and l.get("strike"))]
        if not legs:
            return ""
        l0 = legs[0]
        right = str(l0.get("right") if isinstance(l0, dict)
                    else getattr(l0, "right", ""))[:1].lower()
        act = str(l0.get("action") if isinstance(l0, dict)
                  else getattr(l0, "action", ""))[:1].lower()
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
        # ---- 1. realistic fill: slippage vs his stated number -------------
        if mid is None and legs:
            try:
                import james_pipe as jp
                mid = jp.spread_credit_mid(under, expiry, legs)
            except Exception:
                mid = None
        if mid and tcredit:
            try:
                slip = abs(float(mid) - float(tcredit)) / \
                    max(abs(float(tcredit)), 0.01)
                if slip > 0.30:
                    score -= 30
                    reasons.append(f"late: market {mid:g} vs his "
                                   f"{float(tcredit):g} ({slip*100:.0f}% off)")
                elif slip > 0.15:
                    score -= 15
                    reasons.append(f"drift: {slip*100:.0f}% off his number")
            except (TypeError, ValueError):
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
