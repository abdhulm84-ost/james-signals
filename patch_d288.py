# -*- coding: utf-8 -*-
"""patch_d288.py — the overnight-shut gates (2026-12-11).

Three defects from the post-bell rows (the user's "no silly errors"):
1. the close-FAILED retry storm (TL5115): the immediate-fail paths never
   set the D201 backoff -> the manage loop re-fired the close every cycle
   into a venue that refuses PM-settled closes after the bell on expiration.
2. the settle gap: settle_expired skipped same-day expiries, so an expired
   0DTE could neither close (venue refuses) nor settle (date not rolled) —
   it just stormed all night.
3. the TPO re-place loop (TL5101): the stuck-check treats an unfilled
   overnight GTC as stuck (mark < tpo_px + age > 600) and cancel/re-places
   every ~10 min; a refused TPO place was still marked 'resting' (TL5115
   logged resting with tpo_id=None).
"""
import ast
import pathlib
import sys

P = pathlib.Path(__file__).parent / "james_pipe.py"
src = P.read_text(encoding="utf-8")
orig = src


def sub(anchor, repl, label):
    global src
    n = src.count(anchor)
    assert n == 1, f"{label}: anchor count {n} != 1"
    src = src.replace(anchor, repl, 1)
    print(f"OK  {label}")


# ---------------------------------------------------------------- helpers
HELPERS = '''def _close_refusal_dead(reason):
    """D288 (2026-12-11): the venue's EXPIRATION/market-shut refusal class —
    'orders for PM-settled index options cannot be placed after market close
    on expiration' (the TL5115 storm's exact reason). Once the venue says
    this, no retry can ever close the contract: only the official-close
    settlement can."""
    _r = str(reason or "").lower()
    # ONLY the terminal class. A bare "market is closed"/"outside regular"
    # refusal is TRANSIENT (a live 12/18 contract trades again at the open)
    # and must keep the plain D201 30-min backoff — never _close_dead.
    return any(x in _r for x in ("after market close on expiration",
                                 "on expiration", "pm-settled",
                                 "has expired", "expired contract"))


def _close_fail_guard(t, reason):
    """D288: every immediate close-fail must arm the D201 backoff. The fail
    paths returned WITHOUT setting `_close_retry_at`, so the top-of-function
    backoff never engaged and manage_once re-fired the close every cycle
    (TL5115: a 'close FAILED' ALERT every ~90s from 16:22 ET)."""
    try:
        t["_close_retry_at"] = time.time() + 1800
        if _close_refusal_dead(reason):
            t["_close_dead"] = True
            t["_close_retry_at"] = time.time() + 6 * 3600
    except Exception:
        pass


def close_trade(t, exit_price, reason, st):
    # D201 (2026-12-01): the close-attempt BACKOFF.'''

sub("def close_trade(t, exit_price, reason, st):\n    # D201 (2026-12-01): the close-attempt BACKOFF.",
    HELPERS.split("def close_trade(t, exit_price, reason, st):\n    # D201 (2026-12-01): the close-attempt BACKOFF.")[0]
    + "def close_trade(t, exit_price, reason, st):\n    # D201 (2026-12-01): the close-attempt BACKOFF.",
    "helpers before close_trade")

# ------------------------------------------------- 1. expired post-bell gate
GATE = '''            book_tradier_close(t, _mk, st)
            return
        # D288 (2026-12-11, the user's "no silly errors"): an expired /
        # expiring-today option after the bell has NO close left — the venue
        # refuses PM-settled closes on expiration and the contract settles
        # at the official close. Route to the expiry settle instead of the
        # retry storm (TL5115: a close-FAILED ALERT every cycle from 16:22
        # ET into a refusal that can never clear).
        _exp = str(t.get("expiry") or "")
        if (_exp and _exp <= us_today().isoformat()
                and not market_open_now()):
            t["_close_dead"] = True
            t["_close_retry_at"] = time.time() + 6 * 3600
            if "D288" not in str(t.get("fill_note") or ""):
                t["fill_note"] = (t.get("fill_note") or "") + (
                    f" | D288 expired {t.get('expiry')} post-bell — "
                    f"settles at the official close")
                ledger_row({**t, "event": "ALERT", "reason": t["fill_note"]})
                push(f"⌛ {t['id']} {t.get('instrument')} — expired at the "
                     f"bell, close is impossible; settles at the official "
                     f"close (D288)", st)
                log(f"D288 {t['id']}: expired {t.get('expiry')} post-bell — "
                    f"routed to expiry settle")
                save_state(st)
            return
        _cq = t.pop("close_qty", None) or t.get("qty") or 1'''

sub("            book_tradier_close(t, _mk, st)\n            return\n        _cq = t.pop(\"close_qty\", None) or t.get(\"qty\") or 1",
    GATE, "expired post-bell gate")

# ------------------------------------------------- 2. fail guards at 5 sites
sub('''        if not ex.ok:
            t["fill_note"] = f"close FAILED: {ex.reason}"
            ledger_row({**t, "event": "ALERT", "reason": t["fill_note"]})
            push(f"⚠️ CLOSE FAILED {t['symbol']} — {ex.reason}", st)
            save_state(st)
            return''',
    '''        if not ex.ok:
            t["fill_note"] = f"close FAILED: {ex.reason}"
            _close_fail_guard(t, ex.reason)          # D288
            ledger_row({**t, "event": "ALERT", "reason": t["fill_note"]})
            push(f"⚠️ CLOSE FAILED {t['symbol']} — {ex.reason}", st)
            save_state(st)
            return''',
    "fail guard tradier_stock")

sub('''        ex = _venue_exec(t).close(t, limit_price=_lim, qty=_cq)
        if not ex.ok:
            t["fill_note"] = f"close FAILED: {ex.reason}"
            ledger_row({**t, "event": "ALERT", "reason": t["fill_note"]})''',
    '''        ex = _venue_exec(t).close(t, limit_price=_lim, qty=_cq)
        if not ex.ok:
            t["fill_note"] = f"close FAILED: {ex.reason}"
            _close_fail_guard(t, ex.reason)          # D288
            ledger_row({**t, "event": "ALERT", "reason": t["fill_note"]})''',
    "fail guard venue close")

sub('''        log(f"bb close FAILED {t['symbol']}: {r['reason']} — stays open")
        return''',
    '''        log(f"bb close FAILED {t['symbol']}: {r['reason']} — stays open")
        _close_fail_guard(t, r.get("reason"))        # D288
        return''',
    "fail guard bb")

sub('''        log(f"opt close FAILED {t['opt_id']}: {e} — stays open")
        return''',
    '''        log(f"opt close FAILED {t['opt_id']}: {e} — stays open")
        _close_fail_guard(t, e)                      # D288
        return''',
    "fail guard opt")

sub('''            log(f"tiger close FAILED {t['symbol']}: {e} — position stays open")
            return''',
    '''            log(f"tiger close FAILED {t['symbol']}: {e} — position stays open")
            _close_fail_guard(t, e)                  # D288
            return''',
    "fail guard tiger")

# ------------------------------------------------- 3. settle_expired relax
sub('''        exp = str(t.get("expiry") or "")
        if not exp or exp >= us_today().isoformat():
            continue
        if t.get("status") not in ("open_tradier", "close_pending"):
            continue
        legs = t.get("legs") or []
        if any(_occ_key(t, l) in pos for l in legs):
            continue                       # still at the broker: keep closing''',
    '''        exp = str(t.get("expiry") or "")
        if not exp:
            continue
        _today = us_today().isoformat()
        _same_day = (exp == _today)
        if exp > _today:
            continue
        # D288: a same-day expiry may settle once the session is over (or the
        # venue proved the close is dead). The pre-bell guard keeps the day's
        # own closes first; after the bell the only truth left is the official
        # close — a PM-settled 0DTE can neither close (venue refusal) nor wait
        # for the date to roll (the TL5115 storm).
        if _same_day and not (_session_closed_now() or t.get("_close_dead")):
            continue
        if t.get("status") not in ("open_tradier", "close_pending"):
            continue
        legs = t.get("legs") or []
        _dead = bool(t.get("_close_dead")) or (_same_day and _session_closed_now())
        if not _dead and any(_occ_key(t, l) in pos for l in legs):
            continue                       # still at the broker: keep closing''',
    "settle_expired same-day relax")

# ------------------------------------------------- 4. _place_tpo gates
sub('''    if str(t.get("status")) != "open_tradier":
        return
    if t.get("_tpo"):''',
    '''    if str(t.get("status")) != "open_tradier":
        return
    # D288: a dead close (the venue refused on expiration) or a retired TPO
    # (re-place cap) owns no further upkeep — the stops and his exits govern.
    if t.get("_close_dead") or t.get("_tpo_retired"):
        return
    if t.get("_tpo_retry_at") and time.time() < float(t["_tpo_retry_at"]):
        return
    if t.get("_tpo"):''',
    "tpo entry gates")

sub('''        if _ost in ("expired", "canceled", "cancelled", "rejected"):
            log(f"D284 TPO {t.get('id')}: the order {_ost} — re-placing as GTC")
            t["_tpo"] = False''',
    '''        if _ost in ("expired", "canceled", "cancelled", "rejected"):
            if int(t.get("_tpo_replaces") or 0) >= 3:
                t["_tpo_retired"] = True
                log(f"D288 TPO {t.get('id')}: {_ost} x"
                    f"{t.get('_tpo_replaces')} — re-place cap, giving up "
                    f"(stops/his exits still govern)")
                return
            log(f"D284 TPO {t.get('id')}: the order {_ost} — re-placing as GTC")
            t["_tpo"] = False
            t["_tpo_replaces"] = int(t.get("_tpo_replaces") or 0) + 1''',
    "tpo dead-order cap")

sub('''            if (_mk and _tpx and float(_mk) < _tpx
                    and time.time() - _tat > 600):
                try:
                    _TRADIER().cancel(t.get("tpo_id") or "")
                except Exception:
                    pass
                log(f"D284 TPO {t.get('id')}: stuck at {_tpx:g} (the mark "
                    f"{float(_mk):g}) — re-placing")
                t["_tpo"] = False
            else:
                return''',
    '''            if (_mk and _tpx and float(_mk) < _tpx
                    and time.time() - _tat > 600
                    and market_open_now()):
                # D288: the stuck signature (the mark through the line while
                # the order still works) only exists while the tape runs —
                # overnight an unfilled GTC is a HEALTHY rest, not a stuck
                # order (TL5101: cancel/re-place every 10 min all night).
                if int(t.get("_tpo_replaces") or 0) >= 3:
                    t["_tpo_retired"] = True
                    log(f"D288 TPO {t.get('id')}: stuck x"
                        f"{t.get('_tpo_replaces')} — re-place cap, giving up "
                        f"(stops/his exits still govern)")
                    return
                try:
                    _TRADIER().cancel(t.get("tpo_id") or "")
                except Exception:
                    pass
                log(f"D284 TPO {t.get('id')}: stuck at {_tpx:g} (the mark "
                    f"{float(_mk):g}) — re-placing")
                t["_tpo"] = False
                t["_tpo_replaces"] = int(t.get("_tpo_replaces") or 0) + 1
            else:
                return''',
    "tpo stuck market gate")

sub('''    except Exception as e:
        log(f"D266 TPO place failed {t.get('id')}: {e}")
        return
    t["_tpo"] = True''',
    '''    except Exception as e:
        log(f"D266 TPO place failed {t.get('id')}: {e}")
        t["_tpo_retry_at"] = time.time() + 1800      # D288
        return
    if not getattr(ex, "ok", True):
        # D288: a refused placement is NOT a resting order — never mark the
        # _tpo guard on a no-op (TL5115 logged "resting" with tpo_id=None).
        _why = str(getattr(ex, "reason", "") or "")
        log(f"D288 TPO place refused {t.get('id')}: {_why[:120]}")
        if _close_refusal_dead(_why):
            t["_close_dead"] = True
        t["_tpo_retry_at"] = time.time() + 1800
        return
    t["_tpo"] = True''',
    "tpo refused place")

ast.parse(src)
P.write_text(src, encoding="utf-8")
print(f"\\nWROTE {P}  ({len(src) - len(orig):+d} chars)")
