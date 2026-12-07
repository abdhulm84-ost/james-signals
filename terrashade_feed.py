"""terrashade_feed.py — the free LEVELS layer (TerraShade = the Vexity
substitute).

User 2026-12-06: "you can use tendorshare the free as vexity alternative
if it can be used anywhere for james.." + the URL = TerraShade (the name
was a near-miss). It fits the Vexity slot EXACTLY — the level layer the
D248 exits and the brackets read — for $0.

Surface (verified 2026-12-06, open JSON, no key):
  GET https://terrashade.onrender.com/api/levels?symbol=T
  -> spot, prev_close, call_wall, put_wall, zero_gamma, king, king_gex,
     king_contested, em.daily/weekly/monthly/by_exp.{date}, as_of
  SPY / QQQ / SPX (returns SPXW) / NDX (returns NDXP) all respond with
  native-scale strikes — no rescaling. Their own banner: "Data may be
  delayed or inaccurate" -> the trust-lanes rule applies: ADVISORY ONLY.

ROLE (the frozen-week rule the user set: "first week take the straight
trades... build this as advisory first then promote"): the note rides
the reasons column beside the gate decision (the D254 referee pattern).
It never gates, never exits, never sizes. The level-CROSS exit trigger
(the Vexity wall-cross/flip alert model, replicated by comparing spot to
the levels between polls) is the Wednesday-review promotion item.

THE MANNERS (a free on-render service): 120s per-ticker cache, >=3s
between calls, 200 calls/day cap, and the graceful rule — no network /
429 / bad schema -> None. The pipe never blocks on a free service.

Smoke: python terrashade_feed.py SPX
"""
import datetime
import json
import pathlib
import time
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
TS_BUDGET = HERE / "ts_budget.json"
TS_DISK = HERE / "ts_levels_cache.json"   # D260: the last-good levels survive
                                          # restarts and rate limits
BASE = "https://terrashade.onrender.com"
DAILY_CAP = 200           # be a citizen on a free service
CACHE_TTL = 120           # seconds per ticker read
MIN_GAP = 3.0             # seconds between outbound calls
_CACHE = {}               # sym -> (fetched_ts, data)
_LAST_CALL = [0.0]

# our instrument names -> the TerraShade symbol (it answers SPX -> SPXW,
# NDX -> NDXP itself; the pass-through handles the single stocks it knows)
_TS_SYM = {"SPX500": "SPX", "SPXW": "SPX", "SPX": "SPX", "ES": "SPX",
           "NDX100": "NDX", "NDXP": "NDX", "NDX": "NDX",
           "RUT100": "RUT", "RUTW": "RUT", "RUT": "RUT",
           "SPY": "SPY", "QQQ": "QQQ", "IWM": "IWM", "DIA": "DIA"}


def ts_symbol(under):
    """Our instrument names -> the TerraShade symbol (SPXW/SPX500 -> SPX)."""
    u = str(under or "").split()[0].upper()
    return _TS_SYM.get(u, u)


def _budget_take():
    today = datetime.date.today().isoformat()
    state = {"date": today, "calls": 0}
    if TS_BUDGET.exists():
        try:
            state = json.loads(TS_BUDGET.read_text(encoding="utf-8"))
        except Exception:
            pass
    if state.get("date") != today:
        state = {"date": today, "calls": 0}
    if int(state.get("calls") or 0) >= DAILY_CAP:
        return False
    state["calls"] = int(state.get("calls") or 0) + 1
    try:
        TS_BUDGET.write_text(json.dumps(state), encoding="utf-8")
    except Exception:
        pass
    return True


def _get(path, params=None, timeout=8):
    """One GET. Returns the JSON dict or None. NEVER raises."""
    now = time.time()
    if now - _LAST_CALL[0] < MIN_GAP:
        return None                       # too soon — caller uses cache
    if not _budget_take():
        return None                       # day budget spent
    try:
        url = BASE + path
        if params:
            url += "?" + "&".join(f"{a}={b}" for a, b in params.items())
        req = urllib.request.Request(url, headers={
            "User-Agent": "Mozilla/5.0", "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read().decode("utf-8", "replace")
        _LAST_CALL[0] = time.time()
        try:
            d = json.loads(body)
        except Exception:
            return None
        return d if isinstance(d, dict) else None
    except Exception:
        _LAST_CALL[0] = time.time()
        return None


def _disk_save(sym, d):
    """D260: write-through the last-good levels (atomic per D210)."""
    try:
        allc = {}
        if TS_DISK.exists():
            allc = json.loads(TS_DISK.read_text(encoding="utf-8"))
        allc[sym] = {"ts": time.time(), "data": d}
        tmp = TS_DISK.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(allc), encoding="utf-8")
        tmp.replace(TS_DISK)
    except Exception:
        pass


def _disk_load(sym):
    """D260: the stale copy survives restarts and rate limits (the 12-08
    lesson: a 429 starved the note at the very decision moment it was
    built for)."""
    try:
        allc = json.loads(TS_DISK.read_text(encoding="utf-8"))
        e = allc.get(sym)
        if e and isinstance(e.get("data"), dict) and e["data"].get("spot") is not None:
            _CACHE[sym] = (float(e.get("ts") or 0), e["data"])
            return e["data"]
    except Exception:
        pass
    return None


def levels(ticker):
    """The levels dict for a ticker (ours or theirs), cached 120s.
    None = no data (never raises, never blocks)."""
    sym = ts_symbol(ticker)
    hit = _CACHE.get(sym)
    if hit and time.time() - hit[0] < CACHE_TTL:
        return hit[1]
    try:
        d = _get("/api/levels", {"symbol": sym})
    except Exception:
        d = None                      # the graceful rule holds regardless
    if not isinstance(d, dict) or d.get("spot") is None:
        return hit[1] if hit else _disk_load(sym)   # stale beats absent
    _CACHE[sym] = (time.time(), d)
    _disk_save(sym, d)
    return d


def regime(lv):
    """The derived gamma regime from spot vs the flip (D = derived):
    'neg-γ' (trend/run risk) below the flip, 'pos-γ' (chop) above."""
    try:
        spot = float(lv.get("spot"))
        flip = float(lv.get("zero_gamma"))
    except (TypeError, ValueError):
        return ""
    return "neg-γ" if spot < flip else "pos-γ"


def em_for(lv, expiry):
    """The expected move for an expiry: (move, low, high) or None.
    Matches em.by_exp first, then the monthly band if it is that expiry."""
    exp = str(expiry or "")[:10]
    em = (lv or {}).get("em") or {}
    by = (em.get("by_exp") or {}).get(exp)
    if by and by.get("move") is not None:
        try:
            return (float(by["move"]), float(by.get("low")),
                    float(by.get("high")))
        except (TypeError, ValueError):
            return None
    mon = em.get("monthly") or {}
    if exp and str(mon.get("exp") or "")[:10] == exp and mon.get("move"):
        try:
            return (float(mon["move"]), float(mon.get("low")),
                    float(mon.get("high")))
        except (TypeError, ValueError):
            return None
    return None


def note(under, expiry=None, short=None):
    """The short advisory string for the reasons column ('' = nothing).
    Example: 'ts-levels: SPXW 7354 neg-γ flip 7400, walls 7250/7400,
    EM 12/07 ±92, short 7305 between put wall and flip'
    ADVISORY ONLY — it reads beside the decision and never changes it."""
    try:
        return _note(under, expiry, short)
    except Exception:
        return ""


def _note(under, expiry=None, short=None):
    lv = levels(under)
    if not lv:
        return ""
    try:
        spot = float(lv.get("spot"))
    except (TypeError, ValueError):
        return ""
    sym = str(lv.get("symbol") or ts_symbol(under))
    try:
        spot_s = f"{spot:g}"
    except Exception:
        return ""
    parts = [f"{sym} {spot_s}"]
    flip = lv.get("zero_gamma")
    reg = regime(lv)
    if reg and flip is not None:
        parts.append(f"{reg} flip {float(flip):g}")
    elif reg:
        parts.append(reg)
    pw, cw = lv.get("put_wall"), lv.get("call_wall")
    if pw is not None and cw is not None:
        parts.append(f"walls {float(pw):g}/{float(cw):g}")
    mv = em_for(lv, expiry)
    if mv:
        _e = str(expiry or "")
        parts.append(f"EM {_e[5:7]}/{_e[8:10]} ±{mv[0]:.0f}")
    # the strike fact — only when the strike is on THIS scale (the guard
    # stops SPX strikes being read against SPY walls)
    try:
        k = float(short)
    except (TypeError, ValueError):
        k = None
    if k and 0.5 <= k / max(spot, 0.01) <= 2.0:
        if pw is not None and k <= float(pw):
            parts.append(f"short {k:g} below put wall")
        elif cw is not None and k >= float(cw):
            parts.append(f"short {k:g} above call wall")
        elif flip is not None and k < float(flip):
            parts.append(f"short {k:g} between put wall and flip")
        elif flip is not None:
            parts.append(f"short {k:g} between flip and call wall")
        else:
            parts.append(f"short {k:g} between the walls")
        king = lv.get("king")
        if king is not None and abs(k - float(king)) <= 0.002 * spot:
            parts.append(f"AT THE KING NODE {float(king):g}")
    return "ts-levels: " + ", ".join(parts)


if __name__ == "__main__":
    import sys
    tk = sys.argv[1] if len(sys.argv) > 1 else "SPX"
    lv = levels(tk)
    if not lv:
        print(f"no data for {tk} (network / rate limit / unknown symbol)")
        raise SystemExit(1)
    print(f"{lv.get('symbol')}  spot {lv.get('spot')}  as_of {lv.get('as_of')}")
    print(f"  walls  {lv.get('put_wall')} / {lv.get('call_wall')}"
          f"   flip {lv.get('zero_gamma')}   king {lv.get('king')}"
          f"   regime {regime(lv)}")
    em = (lv.get("em") or {})
    for band in ("daily", "weekly", "monthly"):
        b = em.get(band) or {}
        if b.get("move") is not None:
            print(f"  EM {band:8s} {b.get('exp')}  ±{float(b['move']):.1f}"
                  f"  [{b.get('low')} .. {b.get('high')}]")
    print("  note:", note(tk, short=None))
