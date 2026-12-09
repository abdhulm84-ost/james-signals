"""test_d270_redelivery.py — the re-delivery verdict is per message, not
per batch size (2026-12-10, the user's fixlist: "fix after the bell").

The D56 stale flag was `_stale = len(batch) >= 25` — it parked the reboot's
GENUINE backlog (msgs 5019/5020/5034/5052/5053: five fresh 12/9 calls marked
'stale re-delivery' while his own tickets traded them) while the flush it was
built for (the 11-15 re-stamp storm: ~300 messages at the machine's pace) is
a different SHAPE. D270's verdict per message:
    stale = the flush signature (>=25 msgs at >=90/h of delivery stamps —
            the machine replay rate; the incident ran 98-120/h)
         OR the identity duplicate (the same strikes + stated date already
            delivered on the SAME session day)
    fresh = everything else — the late-but-live backlog trades.

Run: python test_d270_redelivery.py   (exit 0 = green)
"""
import datetime
import sys

import james_pipe as jp

FAILS = []


def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)


# the session day = the stamp's own UTC date (deterministic fixtures)
jp.us_session_at = lambda ts: datetime.date.fromisoformat(str(ts)[:10])


class _M:
    def __init__(self, mid, text, ts, fwd=None):
        self.id = mid
        self.message = text
        self.date = datetime.datetime.fromtimestamp(ts, tz=datetime.timezone.utc)
        self.photo = None
        self.fwd_from = type("F", (), {"date": None})() if fwd is None else \
            type("F", (), {"date": datetime.datetime.fromtimestamp(
                fwd, tz=datetime.timezone.utc)})()


def _ts(y, mo, d, h=12, mi=0):
    return datetime.datetime(y, mo, d, h, mi, tzinfo=datetime.timezone.utc).timestamp()


def _st(delivered=None):
    return {"seen_msg": {}, "open": {}, "closed": {}, "alerts_today": 0,
            "delivered": dict(delivered or {})}


# ---- the identity: strikes + the stated date token --------------------
k = jp._ident_key("Sell SPX 7240P n Buy 7230P n collect $475 for today")
check("identity keys the strike pair", k and k.startswith("7230p|7240p"), str(k))
check("identity keys the stated date", k and k.endswith("#today"), str(k))
k2 = jp._ident_key("buy  MSTR   68C at  3.3 for  12/11\nTargets $4/5/6.6\nSL 1.7")
check("identity sees the MK single-option form", k2 and "68c" in k2 and "12/11" in k2, str(k2))
check("identity is None without a structure",
      jp._ident_key("SPX bouncing well, all Bull Puts will make gains") is None)

# ---- the same-day duplicate parks; the next-day shape trades ----------
T_TXT = "Sell SPX 7240P n Buy 7230P n collect $475 to $480 for today"
key = jp._ident_key(T_TXT)
day_mon = "2026-12-08"
day_tue = "2026-12-09"
st = _st({key: day_mon})           # Monday's 5005 already delivered
check("the same-day copy is a duplicate",
      jp._identity_hit(key, day_mon, st) is True)
check("the NEXT DAY's same strikes is a NEW trade (5019 vs 5005)",
      jp._identity_hit(key, day_tue, st) is False)

# ---- the recording: entry-class only ------------------------------
st2 = _st()
jp._record_identity("we are holding 7240/7230 bull puts, will bounce",
                    _ts(2026, 12, 9), st2)
check("a narrative quoting strikes records NOTHING",
      not st2.get("delivered"), str(st2.get("delivered")))
jp._record_identity(T_TXT, _ts(2026, 12, 9), st2)
check("an entry call records its identity", bool(st2.get("delivered")))

# ---- the batch verdicts -------------------------------------------
# (1) THE USER'S CASES: the reboot's genuine backlog — 30 messages whose
#     stamps SPAN the 5h outage (human pace 6/h), carrying the five parked
#     shapes plus Monday's same-strikes history. All must be FRESH.
fills = [_M(6000 + i, f"ES is chopping here {i}",
            _ts(2026, 12, 9, 7, 40) + i * 600)          # stamps span ~4h
         for i in range(25)]
named = [
    _M(5019, "Sell SPX 7240P n Buy 7230P n collect $475 to $480 for today",
       _ts(2026, 12, 9, 8, 0)),
    _M(5020, "Sell SPX 7235P n Buy 7225P n collect $450 to $440 for today",
       _ts(2026, 12, 9, 8, 5)),
    _M(5034, "SPX Breaking out the band, Sell 7275P n Buy 7260P n collect "
             "$680 to $690 for today", _ts(2026, 12, 9, 9, 0)),
    _M(5052, "Sell SPX 7255P n Buy 7240P n collect $720 for today",
       _ts(2026, 12, 9, 11, 0)),
    _M(5053, "Sell 7250P n Buy 7240P n collect $450 for today - Funded",
       _ts(2026, 12, 9, 12, 0)),
]
st3 = _st({key: day_mon})          # Monday's 7240/7230 is in the history
v = jp._stale_verdicts(named + fills, st3)
check("the reboot backlog is NOT a flush (human pace, stamps span the gap)",
      not any(v.get(str(m.id)) for m in fills), str(v))
for m in named:
    check(f"the fresh 12/9 call trades ({m.id})", v.get(str(m.id)) is False,
          str(v.get(str(m.id))))

# (2) THE D56 INCIDENT: 50 messages replayed in 25 minutes (120/h — the
#     machine pace), never-seen relative-dated content. All STALE.
flush = []
_base = _ts(2026, 11, 15, 16, 53)
for i in range(50):
    _t = ("Sell SPX 7520C n Buy 7530C n collect $510 for today" if i == 0
          else "old signal %d for today" % i)
    flush.append(_M(4300 + i, _t, _base + i * 30))     # 50 msgs / 25 min
v2 = jp._stale_verdicts(flush, _st())
check("the re-stamp flush parks (machine pace 120/h)",
      all(v2.get(str(m.id)) for m in flush),
      str([m.id for m in flush if not v2.get(str(m.id))]))
check("the flush parks the 4331-class never-seen content too",
      v2.get("4300") is True)

# (3) the batch-size floor stays: a small machine-paced burst is NOT a
#     flush (the 5-message listener-drop class stays fresh).
small = [_M(7000 + i, f"quick note {i}", _ts(2026, 12, 9, 8, i)) for i in range(5)]
v3 = jp._stale_verdicts(small, _st())
check("a small burst is not a flush", not any(v3.values()), str(v3))

# (4) the same-day duplicate inside a recovery batch parks.
dup_txt = "Sell SPX 7255P n Buy 7240P n collect $720 for today"
dups = [_M(5100, dup_txt, _ts(2026, 12, 9, 10, 0)),
        _M(5101, dup_txt, _ts(2026, 12, 9, 10, 1))]
v4 = jp._stale_verdicts(dups, _st())
check("the first copy is fresh", v4.get("5100") is False, str(v4))
check("the second copy is the duplicate", v4.get("5101") is True, str(v4))

# (5) a cross-day re-call of a WEEKLY (the D219 add class) stays fresh:
#     same strikes + same stated expiry, a new session day.
wk_txt = "Sell AMD 440P n Buy 435P n collect $253 for 12/18"
k_wk = jp._ident_key(wk_txt)
st5 = _st({k_wk: "2026-12-09"})
v5 = jp._stale_verdicts([_M(5200, wk_txt, _ts(2026, 12, 10, 15, 0))], st5)
check("the cross-day weekly re-call is the ADD, not a duplicate",
      v5.get("5200") is False, str(v5))

# (6) fwd_from restores the TRUE send time (the re-stamp class).
m_fwd = _M(5300, "x", _ts(2026, 12, 9, 12, 0), fwd=_ts(2026, 12, 1, 12, 0))
check("fwd_from wins over the delivery stamp",
      jp._true_send_ts(m_fwd) == _ts(2026, 12, 1, 12, 0))
m_plain = _M(5301, "x", _ts(2026, 12, 9, 12, 0))
check("no forward keeps the delivery stamp",
      jp._true_send_ts(m_plain) == _ts(2026, 12, 9, 12, 0))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)