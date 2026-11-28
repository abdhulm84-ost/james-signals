🔧 WEEKEND FIX REVIEW — Sat 2026-11-28 (auto-pilot build while you were out)

TEN fixes built, tested, registered, tagged: D172 (v18) + D173–D181 (v19).
Suite: 121 files, 0 failed. All live after the restart.

What each closes (Friday's losses, one by one):
• D172 combine leg-sides (v18): TL4715's book vertical became a venue naked
  pair (the single-letter 'b' was sold). Canonical codes + fail-closed side
  mapping + the naked gate on combined shapes. 18 checks.
• D173 close fill-miss: the cancel lost TL4696's FILLED close (42130565
  @14.20 = +$1,150 unbooked) — re-verify the fill after every cancel, never
  drop the order id without a terminal state. 6 checks.
• D174 spot-for-all-shorts: the ITM guard ran only on 2-legs — the 4-leg
  replica entered blind (4709). Any short structure now needs a band-checked
  spot (0.4–2.5x the strikes) or parks. 9 checks.
• D175 RUT quote map: RUTW → US2000 (BlackBull's real symbol; "RUT" returned
  None from ALL THREE sources — every RUT guard ran blind). 5 checks.
• D176 stop bad-print band: TL4696's stop fired on 36.00 for a 35-wide
  spread (post-close garbage). Marks outside [0, width] are ignored for the
  cycle, loudly; the position stays. 11 checks.
• D177 claim-vs-mark exit guard: his "+65%" (msg 4750) vs our loss-mark on
  TL4709 = CLAIM CONFLICT → hold, alarm, do not fill. Trim-size %s ("trim
  80% on") are exempt; agreeing claims still close. 6 checks.
• D178 ticket date parse: "UNG 10.000 C 12/02" read 12/02 as strikes 12+2
  and the median guard parked a legit ticket. The date after a written
  strike+right is the expiry — text_strikes already knew; text_spread had
  drifted (the D126 lesson). 7 checks.
• D179 expiry text-wins: image-only 4711 guessed next-Friday (12/04); its
  text twin "for today" (11/27) was deduped and the wrong rest stood (the
  TL4702 repeat). A GUESSED rest now cancels + re-places on the text date
  through place.txt; a FILLED wrong-expiry only alarms (no live flip). 9 checks.
• D180 predictive gate: 4698's "gains on 40/60 bear calls" rode the brain's
  entry label. Future-gain-talk + named structure + no command = narrative
  (the 3284 card contract exempt three ways); equity-scale strikes under an
  index root park regardless of a ticker mention. 10 checks.
• D181 schedule-note carve: "Market closes at 12 CST otherwise…gains"
  matched close+gains ACROSS clauses → narrative, not an exit. 7 checks.

88 new checks in 10 test files · register rows D172–D181 · fixture repairs
(the D164-aligned test_bracket, date-pinned capture/holiday, spot-scaled
tier/d157/d161, D173-stateful exit-speed, half-day-tolerant stale) · 6 test
fixture rows cleaned from the live park register.

Tracker: all 10 fix items → COMPLETED (the localhost page refreshes itself).
Weekend package items (park-lane, mental mode, BB, backup, own-strategy)
remain queued for your review.
