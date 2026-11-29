🔧 BB LANE REDESIGN REVIEW — 2026-11-30 — VERDICT: KEEP

Scope: the BlackBull index-CFD lane end-to-end (trigger → fire → bracket →
close → book). Read-only review — nothing changed in the live flow.

1. THE BOOK (figure corrected vs the register row)
The D164 register's −$129.22 was the 11-26 diagnosis snapshot. Friday's
B1795789143 (+$15.32) brought the lane to its true standing:
  9 trades · net −$113.90 · 4W / 5L
  wins   +12.64 +10.38 +3.24 +15.32  (avg +$10.40)
  losses −5.44 −17.06 −21.76 −22.74 −88.48  (avg −$31.10)

2. THE BLEED ANATOMY — 98% was two mechanics, both already fixed (D164)
  • chase (450-pt)            −$88.48 = 78% of gross losses
    FIXED: fire only ≤0.4% past the trigger; beyond that the plan expires.
  • stop sitting ON the line  −$22.74 (stopped on the 26,150 tick itself)
    FIXED: stop buffered 0.3% beyond the thesis line.
  • the rest ≈ washed by the small wins: −$5.44 (pre-D164 command exit),
    −$21.76 (a genuine stop), −$17.06 (a stale-tick mislabel, see §4).

3. THE ARCHITECTURE IS SOUND — server-side brackets (KEEP)
open_cfd attaches SL/TP at the BROKER at entry (bb_executor.py). The venue
enforces the bracket even when our feed lags. 4 of 9 closes were the
broker's own bracket firing first, booked at venue-true prices by the D111
deal-history recovery ("recovered from deal history"). A stale print can
mislabel our bookkeeping but can never leave the position naked. This is
the lane's real strength — keep it.

4. STALE-TICK MISLABELS — cosmetic, noted (not fixed)
B1795098590: our mark saw "target hit (27458.40 ≤ 27500)" while the
position had ALREADY stopped at the broker — the recovered close was
27750.00 and the booked P&L −$17.06 is the venue truth. The BB tick feed
can lag (Friday's RUT print 2,742.97 sat +8–17 rich vs the ~2,726–2,735
charts). Only the REASON label lied, never the outcome. Becomes material
only if the lane ever drops server brackets for manage-side exits.

5. THE ONE REAL GAP — Russell is blind (reshape item, awaiting your word)
bb_config.json's symbols map has NO RUT / RUTW / US2000 key. BlackBull's
Russell IS "US2000" (the D175 quote map already knows this). So a RUT
level post can ARM (RUT is in the parser's instrument list) but the fire
dies at symbol resolution → "no BlackBull symbol for RUT" → ledger-only.
Live proof: the ledger's msg-3482 LOGGED row. Friday's RUT-heavy flow
reached RUT via OPTIONS only — the index-CFD lane sat out his #2 index.
Fix = 3 config keys ("RUT"/"RUTW"/"US2000" → "US2000"), no code change.
NOT applied: that is a coverage LOOSENING — your call.

6. LEVEL OFFSET — watch item (no reshape)
His levels are drawn on his charts; we fire on the BB CFD print. Observed:
SPX ≈ 1 pt agreement (good), RUT +8–17 rich (the stale-print class). The
0.4% chase band absorbs entry-side offset (on NDX ~26,000 that is 104 pts).
No trade has been lost to offset. Watch; do not reshape.

7. THE EVIDENCE GATE — n=1 since the mechanics fix
Friday's +$15.32 was the ladder target's first live test: short 26,573.2
(0.026% past the 26,580 trigger — well inside the chase band), exited at
the SECOND line 26,420.00 exactly as designed — the lane's best win. One
trade is not evidence. GATE: re-judge the win/loss asymmetry at 10
post-D164 trades (or Dec 15, whichever comes first). If wins still
average under losses → halve notional_usd or park the lane.

VERDICT: KEEP the lane.
  • 1 proposed fix  — Russell coverage (config-only), awaiting go
  • 1 watch gate    — the n=10 asymmetry re-judge
  • 1 cosmetic note — stale-tick reason labels (§4)
Nothing in the live flow was loosened or tightened by this review.
