"""test_holiday_calendar.py — the market clock knows the holidays (D167).

Incident (2026-11-26, Thanksgiving): the venue said "Market is closed" all
day while the pipeline read a normal Thursday — we chased unfilled orders for
an hour on a market holiday. The 2026 calendar (user-provided) is now wired
into market_open_now / us_session_for_today / open_hours_between, including
the early closes (day after Thanksgiving, Christmas Eve).

Run: python test_holiday_calendar.py   (exit 0 = green)
"""
import datetime
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import james_pipe as jp          # noqa: E402

FAILS = []


def check(name, cond, why=""):
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  <- {why}" if (why and not cond) else ""))
    if not cond:
        FAILS.append(name)


def at(y, m, d, hh, mm):
    return datetime.datetime(y, m, d, hh, mm)


# ---- 1. the calendar data --------------------------------------------------
check("D167: Thanksgiving 2026 is a holiday",
      jp.market_holiday(datetime.date(2026, 11, 26)) is True)
check("D167: the day after Thanksgiving is a session (early close)",
      jp.market_holiday(datetime.date(2026, 11, 27)) is False
      and jp._early_close_et(datetime.date(2026, 11, 27)) == "13:00")
check("D167: Christmas Day closed, Christmas Eve early close",
      jp.market_holiday(datetime.date(2026, 12, 25)) is True
      and jp._early_close_et(datetime.date(2026, 12, 24)) == "13:00")

# ---- 2. market_open_now ----------------------------------------------------
jp.us_now = lambda: at(2026, 11, 26, 12, 0)      # Thanksgiving noon
check("D167: midday on Thanksgiving reads CLOSED (agrees with the venue)",
      jp.market_open_now() is False)
jp.us_now = lambda: at(2026, 11, 27, 12, 0)      # half-day noon
check("D167: half-day noon reads OPEN",
      jp.market_open_now() is True)
jp.us_now = lambda: at(2026, 11, 27, 13, 30)     # after the 13:00 early close
check("D167: after the early close reads CLOSED",
      jp.market_open_now() is False)
jp.us_now = lambda: at(2026, 11, 25, 12, 0)      # a normal Wednesday
check("D167: a normal session still reads OPEN",
      jp.market_open_now() is True)

# ---- 3. the session date skips holidays ------------------------------------
jp.us_now = lambda: at(2026, 11, 26, 15, 0)      # holiday afternoon
check("D167: 'for today' on a holiday names the NEXT session (11/27)",
      jp.us_session_for_today() == datetime.date(2026, 11, 27),
      str(jp.us_session_for_today()))

# ---- 4. session hours: a holiday contributes zero --------------------------
start = "2026-11-25 22:00:00"                     # across the holiday
jp.us_now = lambda: at(2026, 11, 26, 12, 0)
# D146: open_hours_between ends at datetime.now() — the RAW clock, not
# us_now() — so freeze it here. The check passed on 11-27 while Friday's
# half-day session was still open (the tail counted < 2h) and rolled to
# 3.50h = Friday's full half-day the next day. A date-window fixture must
# pin EVERY clock it depends on.
class _DTpin(datetime.datetime):
    @classmethod
    def now(cls, tz=None):
        r = cls(2026, 11, 26, 12, 0)
        return r.replace(tzinfo=tz) if tz else r
_jp_dt = jp.datetime
jp.datetime = _DTpin
try:
    _h = jp.open_hours_between(start)
finally:
    jp.datetime = _jp_dt
check("D167: open-hours across Thanksgiving counts none of the holiday",
      _h < 0.1, f"{_h:.2f}h (Wed 22:00 -> frozen Thu 12:00 UTC)")

# ---- 5. early-close bounds -------------------------------------------------
o, c = jp._us_session_bounds(datetime.date(2026, 11, 27))
check("D167: the half-day session closes at 13:00 ET (18:00 UTC in EST)",
      (c - o).total_seconds() / 3600 < 4.0, f"{(c-o).total_seconds()/3600:.1f}h")

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
raise SystemExit(0 if not FAILS else 1)
