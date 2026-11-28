🔧 BUILD WRAP — v14 MARKET CALENDAR (D167), PIPE RESTARTED

WHAT IT FIXES: the market clock now knows the holidays. Thanksgiving read as a normal Thursday while the venue said "Market is closed" all day — an hour of chasing unfilled orders on a holiday. us_market_calendar.json (your 2026 list) is now wired into the clock: holidays closed all day, early closes end at 13:00 ET (day after Thanksgiving, Christmas Eve), 'for today' skips holidays, open-hours count zero on them.

REMAINING 2026 CALENDAR (marked):
• Fri Nov 27 — EARLY CLOSE 13:00 ET (tomorrow — the three resting entries fill at its open)
• Thu Dec 24 — EARLY CLOSE 13:00 ET
• Fri Dec 25 — CLOSED (Christmas)

SUITE: 1427 checks 0 fails → v14-market-calendar (ed5b199) → pipes restarted → PREFLIGHT OK.
ROLLBACK: git checkout v13-image-credit.

Book: 3 entries queued for Friday's half-day. Pre-open norm is live: the venue clock is now checked first — and the clock itself is no longer blind.
