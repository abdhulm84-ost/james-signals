"""flow_feed.py — the OPRA option-flow layer (the Unusual Whales API).

User 2026-12-04 (the production-sequence step 2 — the sub landed): "yep
wire it i have api key now". This is the feed the lifecycle-gap map asked
for:
  ENTRY TIMING   the flow confirms the pull-back moment (the dynamic-entry
                 build reads this)
  EXIT VERIFY    smart money leaving before the mark moves
  DIRECTION      the independent conviction layer — the "Advantage with
                 indicators" uncalled-trades class

Contract (the same as the LSE flow_side): flow_side(under, minutes)
  -> (side, detail, age)  side = BULLISH / BEARISH / MIXED / "" (unknown).
  The LSE rule (premium in calls vs puts at the 1.5x threshold), upgraded
  by the UW trade side-tags when present: a trade tagged ASK is buyer-
  initiated (call@ask bullish, put@ask bearish), BID is seller-initiated
  (the mirror), MID splits neutral. The tag weighting beats raw call/put
  premium — that is the "every US options trade tagged ask, bid or mid"
  tier feature.

The budget: UW Starter = 25,000 req/month. The 60s per-ticker cache plus
decision-moment callers keeps us around 400-600/day; DAILY_CAP hard-stops
a runaway loop. THE GRACEFUL RULE: no key / no network / no schema ->
("", {}, None) — the flow NEVER blocks a trade (a wrong trade is worse
than a missed one).

Key: flow_config.json {"api_key": "..."} (git-ignored) or env UW_API_KEY.
Smoke: python flow_feed.py SPX
"""
import datetime
import json
import os
import pathlib
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
FLOW_CFG = HERE / "flow_config.json"
FLOW_BUDGET = HERE / "flow_budget.json"
BASE = "https://api.unusualwhales.com"
DAILY_CAP = 400              # ~12% of the 25k/month budget, cache absorbs rest
CACHE_TTL = 60               # seconds per ticker read
_CACHE = {}

_UW_ROOTS = {"SPX500": "SPX", "SPXW": "SPX", "SPX": "SPX",
             "NDX100": "NDX", "NDXP": "NDX", "NDX": "NDX",
             "RUT100": "RUT", "RUTW": "RUT", "RUT": "RUT",
             "VIX": "VIX", "SPY": "SPY", "QQQ": "QQQ", "IWM": "IWM"}


def _key():
    """The API key: flow_config.json first, env fallback. '' = not wired."""
    try:
        cfg = json.loads(FLOW_CFG.read_text(encoding="utf-8"))
        k = str(cfg.get("api_key") or "").strip()
        if k:
            return k
    except Exception:
        pass
    return os.environ.get("UW_API_KEY", "").strip()


def uw_ticker(under):
    """Our instrument names -> the UW ticker (SPXW/SPX500 -> SPX)."""
    u = str(under or "").split()[0].upper()
    return _UW_ROOTS.get(u, u)


def _budget_take():
    today = datetime.date.today().isoformat()
    state = {"date": today, "calls": 0}
    if FLOW_BUDGET.exists():
        try:
            state = json.loads(FLOW_BUDGET.read_text(encoding="utf-8"))
        except Exception:
            pass
    if state.get("date") != today:
        state = {"date": today, "calls": 0}
    if int(state.get("calls") or 0) >= DAILY_CAP:
        return False
    state["calls"] = int(state.get("calls") or 0) + 1
    try:
        FLOW_BUDGET.write_text(json.dumps(state), encoding="utf-8")
    except Exception:
        pass
    return True


def uw_get(path, params=None, timeout=8):
    """One Bearer GET. Returns the JSON body or None. NEVER raises."""
    k = _key()
    if not k:
        return None
    try:
        url = BASE + path
        if params:
            q = "&".join("%s=%s" % (a, b) for a, b in params.items() if b is not None)
            if q:
                url += "?" + q
        req = urllib.request.Request(url, headers={
            "Authorization": "Bearer " + k, "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8", "replace"))
    except Exception:
        return None


def flow_recent(ticker, min_premium=0):
    """The ticker's recent flow rows (the 60s cache). None = no data."""
    if not ticker or not _key():
        return None
    hit = _CACHE.get(ticker)
    now = datetime.datetime.now(datetime.timezone.utc).timestamp()
    if hit and now - hit[0] < CACHE_TTL:
        return hit[1]
    if not _budget_take():
        return (hit[1] if hit else None)
    body = uw_get("/api/stock/%s/flow-recent" % ticker,
                  {"min_premium": min_premium} if min_premium else None)
    rows = None
    if isinstance(body, list):
        rows = body                    # the bare-array response shape
    elif isinstance(body, dict):
        data = body.get("data")
        if isinstance(data, list):
            rows = data
        elif isinstance(data, dict):
            for v in data.values():
                if isinstance(v, list):
                    rows = v
                    break
    _CACHE[ticker] = (now, rows)
    return rows


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def flow_side(under, minutes=10):
    """(side, detail, age) from the UW flow window. Same contract as the
    LSE flow_side. The ask/bid/mid trade tags weight the sign when present;
    the call/put premium split (the 1.5x rule) is the fallback."""
    tk = uw_ticker(under)
    rows = flow_recent(tk)
    if not rows:
        return "", {}, None
    tagged = net = cp = pp = 0.0
    newest = None
    cutoff = (datetime.datetime.now(datetime.timezone.utc)
              - datetime.timedelta(minutes=minutes))
    for r in rows:
        if not isinstance(r, dict):
            continue
        ts = str(r.get("timestamp") or r.get("ts") or r.get("print_ts") or
                 r.get("created_at") or "")
        if ts:
            try:
                if datetime.datetime.fromisoformat(
                        ts.replace("Z", "+00:00")) < cutoff:
                    continue          # outside the window — skip
            except Exception:
                pass
        prem = _num(r.get("premium") or r.get("total_premium"))
        ct = str(r.get("option_type") or r.get("contract_type") or
                 r.get("type") or "").lower()
        is_call = ct.startswith("c")
        is_put = ct.startswith("p")
        if not prem and r.get("theo") is not None and r.get("size"):
            prem = _num(r.get("theo")) * _num(r.get("size")) * 100
        tags = [str(x).lower() for x in (r.get("tags") or [])]
        side_tag = str(r.get("side") or r.get("trade_side") or
                       r.get("aggressor_side") or "").lower()
        if "ask_side" in tags:
            side_tag = "ask"
        elif "bid_side" in tags:
            side_tag = "bid"
        sent = ""
        if "bullish" in tags:
            sent = "bullish"
        elif "bearish" in tags:
            sent = "bearish"
        if is_call:
            cp += prem
        elif is_put:
            pp += prem
        if sent:
            net += prem if sent == "bullish" else -prem
            tagged += prem
        elif is_call or is_put:
            if "ask" in side_tag:
                net += prem if is_call else -prem
                tagged += prem
            elif "bid" in side_tag:
                net += -prem if is_call else prem
                tagged += prem
            # 'mid'/empty = the neutral split: no sign weight
        ts = str(r.get("timestamp") or r.get("ts") or r.get("print_ts") or
                 r.get("created_at") or r.get("nbbo_ask_time") or
                 r.get("nbbo_bid_time") or "")
        if ts and (newest is None or ts > newest):
            newest = ts
    total = cp + pp
    if total <= 0:
        return "", {"prints": len(rows)}, None
    if tagged > 0:
        # the tagged read: the sign of the aggressor-weighted premium
        if net >= 0.2 * tagged:
            side = "BULLISH"
        elif net <= -0.2 * tagged:
            side = "BEARISH"
        else:
            side = "MIXED"
    elif cp >= 1.5 * pp:
        side = "BULLISH"
    elif pp >= 1.5 * cp:
        side = "BEARISH"
    else:
        side = "MIXED"
    age = None
    if newest:
        try:
            nt = datetime.datetime.fromisoformat(newest.replace("Z", "+00:00"))
            age = int((datetime.datetime.now(datetime.timezone.utc)
                       - nt).total_seconds())
        except Exception:
            pass
    return side, {"prints": len(rows), "tagged": round(tagged),
                  "net": round(net), "call_prem": round(cp),
                  "put_prem": round(pp), "src": "uw", "newest_age_s": age}, age


if __name__ == "__main__":
    import sys
    tk = sys.argv[1] if len(sys.argv) > 1 else "SPX"
    if not _key():
        print("no API key — fill flow_config.json or set UW_API_KEY")
        raise SystemExit(1)
    print("ticker:", uw_ticker(tk))
    print("flow_side:", flow_side(tk))


def strike_referee(ticker, strike, right, minutes=10, expiry=None):
    """D254 (advisory): what did this contract ACTUALLY print recently?
    The second opinion on a thin quote — returns (theo, prints) or None.
    Advisory only: it never gates anything in v1 (the promotion is the
    user's word after the week's evidence).

    D259 (2026-12-07): the expiry filter — a bare strike mixes books (the
    7290P read 97.85 from far-month prints while his 12/07 spread traded
    single digits). Pass the trade's expiry and only ITS prints count;
    rows without a matching expiry are never counted when the filter is
    on (the strict read)."""
    try:
        rows = flow_recent(uw_ticker(ticker)) or []
        import datetime as _dt
        cut = _dt.datetime.now(_dt.timezone.utc) - _dt.timedelta(minutes=minutes)
        theos = []
        for r in rows:
            if not isinstance(r, dict):
                continue
            try:
                if abs(float(r.get("strike")) - float(strike)) > 0.01:
                    continue
            except (TypeError, ValueError):
                continue
            rt = str(r.get("option_type") or "")[:1].lower()
            if right and rt and rt != str(right)[:1].lower():
                continue
            if expiry and str(r.get("expiry") or "")[:10] != str(expiry)[:10]:
                continue
            ts = str(r.get("executed_at") or r.get("nbbo_ask_time") or "")
            if ts:
                try:
                    if _dt.datetime.fromisoformat(ts.replace("Z", "+00:00")) < cut:
                        continue
                except Exception:
                    pass
            v = _num(r.get("theo"))
            if v:
                theos.append(v)
        if not theos:
            return None
        return round(sum(theos) / len(theos), 4), len(theos)
    except Exception:
        return None
